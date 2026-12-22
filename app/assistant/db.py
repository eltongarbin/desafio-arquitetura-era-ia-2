import time

import psycopg

from . import config

SCHEMA = f"""
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
    tenant_id    TEXT NOT NULL,
    doc_id       TEXT NOT NULL,
    title        TEXT NOT NULL,
    content      TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, doc_id)
);

CREATE TABLE IF NOT EXISTS tenant_seed_state (
    tenant_id      TEXT PRIMARY KEY,
    initialized_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS chunks (
    id        BIGSERIAL PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    doc_id    TEXT NOT NULL,
    doc_hash  TEXT NOT NULL,
    ordinal   INT NOT NULL,
    title     TEXT NOT NULL,
    content   TEXT NOT NULL,
    embedding VECTOR({config.EMBEDDING_DIMENSIONS}) NOT NULL
);

CREATE TABLE IF NOT EXISTS answer_cache (
    tenant_id TEXT NOT NULL,
    cache_key TEXT NOT NULL,
    question  TEXT NOT NULL,
    response  JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, cache_key)
);

CREATE TABLE IF NOT EXISTS semantic_cache (
    id         BIGSERIAL PRIMARY KEY,
    tenant_id  TEXT NOT NULL,
    question   TEXT NOT NULL,
    embedding  VECTOR({config.EMBEDDING_DIMENSIONS}) NOT NULL,
    response   JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Unscoped legacy cache entries cannot be safely assigned to a tenant.
-- Purge them rather than risking cross-tenant reuse during schema upgrade.
ALTER TABLE answer_cache ADD COLUMN IF NOT EXISTS tenant_id TEXT;
DELETE FROM answer_cache WHERE tenant_id IS NULL;
ALTER TABLE answer_cache ALTER COLUMN tenant_id SET NOT NULL;
ALTER TABLE answer_cache DROP CONSTRAINT IF EXISTS answer_cache_pkey;
ALTER TABLE answer_cache ADD CONSTRAINT answer_cache_pkey PRIMARY KEY (tenant_id, cache_key);

ALTER TABLE semantic_cache ADD COLUMN IF NOT EXISTS tenant_id TEXT;
DELETE FROM semantic_cache WHERE tenant_id IS NULL;
ALTER TABLE semantic_cache ALTER COLUMN tenant_id SET NOT NULL;
CREATE INDEX IF NOT EXISTS semantic_cache_tenant_idx ON semantic_cache (tenant_id);
"""


def connect() -> psycopg.Connection:
    return psycopg.connect(config.DATABASE_URL, autocommit=True)


def init(retries: int = 30) -> None:
    for attempt in range(retries):
        try:
            with connect() as conn:
                conn.execute(SCHEMA)
            return
        except psycopg.OperationalError:
            if attempt == retries - 1:
                raise
            time.sleep(1)


def vector_literal(values: list[float]) -> str:
    return "[" + ",".join(f"{v:.6f}" for v in values) + "]"
