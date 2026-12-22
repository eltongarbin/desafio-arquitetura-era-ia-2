import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException
from opentelemetry import propagate

from . import cache, db, hr, knowledge, llm, retrieval, telemetry
from .prompt import build_messages
from .schemas import AskRequest, AskResponse, DocumentRequest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    telemetry.setup()
    db.init()
    knowledge.seed()
    yield


app = FastAPI(title="Vereda RH - assistente", lifespan=lifespan)


def require_tenant(tenant_id: str | None) -> str:
    if not tenant_id:
        raise HTTPException(status_code=401, detail="tenant não identificado")
    return tenant_id


def require_hr(role: str | None) -> None:
    if role != "hr":
        raise HTTPException(status_code=403, detail="apenas o RH da empresa pode gerenciar documentos")


def parse_model_output(text: str) -> tuple[str, list[str]]:
    try:
        data = json.loads(text)
        return str(data["answer"]), [str(s) for s in data.get("sources", [])]
    except (ValueError, KeyError, TypeError):
        return text, []


def _usage_count(usage: dict, *keys: str) -> int:
    for key in keys:
        value = usage.get(key)
        if isinstance(value, (int, float)) and value >= 0:
            return int(value)
    return 0


def _set_model_usage(span, usage: dict) -> None:
    prompt_details = usage.get("prompt_tokens_details") or usage.get("input_tokens_details") or {}
    input_tokens = _usage_count(usage, "prompt_tokens", "input_tokens")
    output_tokens = _usage_count(usage, "completion_tokens", "output_tokens")
    cached_tokens = _usage_count(
        prompt_details,
        "cached_tokens",
        "cache_read_input_tokens",
    )
    if not cached_tokens:
        cached_tokens = _usage_count(usage, "cache_read_input_tokens", "cached_input_tokens")

    span.set_attribute("gen_ai.usage.input_tokens", input_tokens)
    span.set_attribute("gen_ai.usage.output_tokens", output_tokens)
    span.set_attribute("gen_ai.usage.cache_read.input_tokens", cached_tokens)
    span.set_attribute("app.total_tokens", input_tokens + output_tokens)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(body: AskRequest,
        x_tenant_id: str | None = Header(default=None),
        x_employee_id: str | None = Header(default=None),
        traceparent: str | None = Header(default=None, alias="traceparent")):
    tenant_id = require_tenant(x_tenant_id)
    question = body.question
    personal = hr.is_personal(question)
    parent_context = propagate.extract({"traceparent": traceparent}) if traceparent else None

    with telemetry.tracer.start_as_current_span("ask", context=parent_context) as span:
        span.set_attribute("app.tenant_id", tenant_id)
        span.set_attribute("app.personal_question", personal)
        span.set_attribute("app.has_employee_context", bool(x_employee_id))
        span.set_attribute("app.content_capture.enabled", telemetry.config.OTEL_CAPTURE_CONTENT)
        if telemetry.config.OTEL_CAPTURE_CONTENT:
            span.set_attribute("app.question", question)
            if x_employee_id:
                span.set_attribute("app.employee_id", x_employee_id)

        if not personal:
            with telemetry.tracer.start_as_current_span("cache.exact") as cache_span:
                cached = cache.get_exact(tenant_id, question)
                cache_span.set_attribute("app.cache.hit", cached is not None)
            if cached is not None:
                span.set_attribute("app.origin", "exact_cache")
                return {**cached, "origin": "exact_cache"}

        with telemetry.tracer.start_as_current_span("embedding") as embedding_span:
            embedding_span.set_attribute("gen_ai.operation.name", "embeddings")
            embedding_span.set_attribute("gen_ai.request.model", llm.config.EMBEDDING_MODEL)
            embedding = llm.embed([question])[0]

        if not personal:
            with telemetry.tracer.start_as_current_span("cache.semantic") as cache_span:
                semantic = cache.get_semantic(tenant_id, embedding)
                cache_span.set_attribute("app.cache.hit", semantic is not None)
            if semantic is not None:
                response, similarity = semantic
                span.set_attribute("app.origin", "semantic_cache")
                span.set_attribute("app.semantic_similarity", similarity)
                return {**response, "origin": "semantic_cache"}

        employee = None
        if personal and x_employee_id:
            with telemetry.tracer.start_as_current_span("hr.employee_lookup") as hr_span:
                employee = hr.get_employee(tenant_id, x_employee_id)
                hr_span.set_attribute("app.hr.employee_found", employee is not None)

        with telemetry.tracer.start_as_current_span("retrieval.search") as retrieval_span:
            chunks = retrieval.search(tenant_id, embedding)
            retrieval_span.set_attribute("app.retrieval.result_count", len(chunks))

        messages = build_messages(tenant_id, question, chunks, employee)
        with telemetry.tracer.start_as_current_span("model.answer") as model_span:
            model_span.set_attribute("gen_ai.operation.name", "chat")
            model_span.set_attribute("gen_ai.request.model", llm.config.CHAT_MODEL)
            if telemetry.config.OTEL_CAPTURE_CONTENT:
                for index, message in enumerate(messages):
                    model_span.set_attribute(f"gen_ai.prompt.{index}.role", message["role"])
                    model_span.set_attribute(f"gen_ai.prompt.{index}.content", message["content"])
                model_span.set_attribute("gen_ai.prompt", messages[1]["content"])
            text, usage = llm.chat(messages)
            answer, cited = parse_model_output(text)
            _set_model_usage(model_span, usage)
            if telemetry.config.OTEL_CAPTURE_CONTENT:
                model_span.set_attribute("gen_ai.completion", answer)

        titles = {c["doc_id"]: c["title"] for c in chunks}
        sources = [{"document_id": doc_id, "title": titles[doc_id]} for doc_id in dict.fromkeys(cited)
                   if doc_id in titles]
        response = {"answer": answer, "sources": sources}

        if not personal:
            cache.put_exact(tenant_id, question, response)
            cache.put_semantic(tenant_id, question, embedding, response)

        span.set_attribute("app.origin", "model")
        return {**response, "origin": "model"}


@app.get("/admin/documents")
def list_documents(x_tenant_id: str | None = Header(default=None), x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    return knowledge.list_documents(tenant_id)


@app.post("/admin/documents")
def publish_document(body: DocumentRequest,
                     x_tenant_id: str | None = Header(default=None),
                     x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    try:
        knowledge.upsert_document(tenant_id, body.doc_id, body.title, body.content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    return {"doc_id": body.doc_id, "reindex": knowledge.reindex(tenant_id)}


@app.delete("/admin/documents/{doc_id}")
def revoke_document(doc_id: str,
                    x_tenant_id: str | None = Header(default=None),
                    x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    if not knowledge.delete_document(tenant_id, doc_id):
        raise HTTPException(status_code=404, detail="documento não encontrado")
    return {"doc_id": doc_id, "reindex": knowledge.reindex(tenant_id)}
