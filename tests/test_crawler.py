"""
Testes do bronze layer. O foco aqui é validar que o retry/backoff funciona de
verdade: simulamos um 429 seguido de uma resposta 200 e garantimos que
fetch_top_coins tenta de novo em vez de falhar na primeira tentativa.
"""

from unittest.mock import patch, MagicMock

from bronze.crawler import fetch_top_coins, CoinGeckoRateLimitError


def _mock_response(status_code, json_data=None, text=""):
    mock_resp = MagicMock()
    mock_resp.status_code = status_code
    mock_resp.json.return_value = json_data or []
    mock_resp.text = text
    return mock_resp


@patch("bronze.crawler.requests.get")
def test_fetch_top_coins_retries_after_rate_limit(mock_get):
    # Nota: o backoff real do tenacity roda aqui (alguns segundos), de propósito,
    # pra validar o comportamento de espera-e-tenta-de-novo de ponta a ponta.
    rate_limited = _mock_response(429, text="Too Many Requests")
    success = _mock_response(200, json_data=[{"id": "bitcoin", "current_price": 67000}])

    mock_get.side_effect = [rate_limited, success]

    result = fetch_top_coins(per_page=1)

    assert result == [{"id": "bitcoin", "current_price": 67000}]
    assert mock_get.call_count == 2


@patch("bronze.crawler.requests.get")
def test_fetch_top_coins_succeeds_on_first_try(mock_get):
    mock_get.return_value = _mock_response(
        200, json_data=[{"id": "ethereum", "current_price": 3500}]
    )

    result = fetch_top_coins(per_page=1)

    assert result == [{"id": "ethereum", "current_price": 3500}]
    assert mock_get.call_count == 1
