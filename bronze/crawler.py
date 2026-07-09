"""
Bronze layer: ingestão bruta de dados de mercado de criptomoedas via CoinGecko.

Implementa retry com backoff exponencial pra lidar com rate limiting (HTTP 429)
e falhas transitórias de rede, sem nenhuma transformação do dado — isso é
responsabilidade do silver layer.
"""

import os
import logging
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log,
)

from bronze.db import get_connection, insert_raw_batch

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("bronze.crawler")

COINGECKO_BASE_URL = "https://api.coingecko.com/api/v3"
API_KEY = os.getenv("COINGECKO_API_KEY")
TOP_N_COINS = int(os.getenv("TOP_N_COINS", "50"))


class CoinGeckoRateLimitError(Exception):
    """Levantado quando a CoinGecko responde 429 Too Many Requests."""


class CoinGeckoAPIError(Exception):
    """Levantado pra erros não recuperáveis da API (4xx que não seja 429, 5xx persistente)."""


@retry(
    reraise=True,
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=2, max=60),
    retry=retry_if_exception_type(
        (CoinGeckoRateLimitError, requests.exceptions.ConnectionError, requests.exceptions.Timeout)
    ),
    before_sleep=before_sleep_log(logger, logging.WARNING),
)
def fetch_top_coins(vs_currency: str = "usd", per_page: int = None) -> list[dict]:
    """
    Busca dados de mercado das top N moedas por market cap.

    Backoff exponencial: 2s, 4s, 8s, 16s, até 60s de teto, com até 5 tentativas.
    Rate limit (429) e falhas de conexão/timeout disparam retry; qualquer outro
    erro de API sobe imediatamente sem retry, porque não é um problema transitório.
    """
    per_page = per_page or TOP_N_COINS
    url = f"{COINGECKO_BASE_URL}/coins/markets"
    params = {
        "vs_currency": vs_currency,
        "order": "market_cap_desc",
        "per_page": per_page,
        "page": 1,
        "sparkline": "false",
        "price_change_percentage": "1h,24h,7d",
    }
    headers = {"x-cg-demo-api-key": API_KEY} if API_KEY else {}

    logger.info("Buscando as top %d moedas na CoinGecko...", per_page)
    response = requests.get(url, params=params, headers=headers, timeout=15)

    if response.status_code == 429:
        logger.warning("Rate limit atingido (429). Vou fazer backoff e tentar de novo.")
        raise CoinGeckoRateLimitError("Rate limit em /coins/markets")

    if response.status_code != 200:
        raise CoinGeckoAPIError(
            f"CoinGecko retornou {response.status_code}: {response.text[:200]}"
        )

    return response.json()


def run_bronze_ingestion() -> int:
    """
    Orquestra uma rodada de ingestão bronze: busca os dados brutos e persiste
    sem transformação, com timestamp de ingestão. Retorna o número de registros
    inseridos.
    """
    fetched_at = datetime.now(timezone.utc)

    try:
        coins = fetch_top_coins()
    except (CoinGeckoRateLimitError, CoinGeckoAPIError, requests.exceptions.RequestException) as exc:
        logger.error("Falha ao buscar dados após todas as tentativas: %s", exc)
        raise

    conn = get_connection()
    try:
        inserted = insert_raw_batch(conn, coins, fetched_at)
        logger.info("Inseridos %d registros brutos no bronze layer.", inserted)
        return inserted
    finally:
        conn.close()


if __name__ == "__main__":
    run_bronze_ingestion()
