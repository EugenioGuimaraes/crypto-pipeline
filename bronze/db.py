"""
Camada de acesso a dados do bronze layer.

Princípio do bronze layer: o dado é persistido exatamente como veio da fonte,
sem transformação, junto com metadados de proveniência (fonte e timestamp de
ingestão). Qualquer limpeza ou validação acontece só no silver layer.
"""

import os
import json
import logging

import psycopg2
from psycopg2.extras import execute_values
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("bronze.db")

DATABASE_URL = os.getenv("DATABASE_URL")

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS bronze_crypto_prices (
    id BIGSERIAL PRIMARY KEY,
    source VARCHAR(50) NOT NULL DEFAULT 'coingecko',
    coin_id VARCHAR(100) NOT NULL,
    raw_payload JSONB NOT NULL,
    fetched_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_bronze_coin_id ON bronze_crypto_prices (coin_id);
CREATE INDEX IF NOT EXISTS idx_bronze_fetched_at ON bronze_crypto_prices (fetched_at);
"""

INSERT_SQL = """
INSERT INTO bronze_crypto_prices (source, coin_id, raw_payload, fetched_at)
VALUES %s
"""


def get_connection():
    """Abre uma conexão com o Postgres e garante que a tabela bronze existe."""
    if not DATABASE_URL:
        raise RuntimeError(
            "DATABASE_URL não configurado. Copie .env.example para .env e preencha."
        )

    conn = psycopg2.connect(DATABASE_URL)
    with conn, conn.cursor() as cur:
        cur.execute(CREATE_TABLE_SQL)
    return conn


def insert_raw_batch(conn, coins: list[dict], fetched_at) -> int:
    """
    Insere o payload bruto de cada moeda como uma linha, preservando o JSON
    original inteiro em raw_payload. coin_id é extraído só pra indexação,
    não é uma transformação do dado em si.
    """
    if not coins:
        return 0

    rows = [
        ("coingecko", coin.get("id", "unknown"), json.dumps(coin), fetched_at)
        for coin in coins
    ]

    with conn, conn.cursor() as cur:
        execute_values(cur, INSERT_SQL, rows)

    return len(rows)
