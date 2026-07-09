# Crypto Pipeline

Pipeline de dados de criptomoedas em camadas (bronze -> silver -> gold), com ingestão
resiliente via retry/backoff, validação assistida por IA e uma API para consumo dos
dados processados.

## Arquitetura

```
CoinGecko API
     |
     v
[ Bronze ]  ingestão bruta, sem transformação, com retry/backoff exponencial
     |
     v
[ Silver ]  limpeza, deduplicação, enriquecimento e validação multi-agent (LLM)
     |
     v
[ Gold ]    agregações, rankings, métricas de volatilidade
     |
     v
[  API  ]   exposição dos dados prontos para consumo (NestJS + Swagger)
```

## Por que bronze/silver/gold

Esse desenho separa claramente "dado como veio da fonte" de "dado confiável para
decisão". Isso facilita auditoria (sempre dá pra voltar no raw payload original),
reprocessamento (se a lógica de validação mudar, não precisa raspar tudo de novo) e
testes (cada camada é testável isoladamente).

## Stack

- **Bronze**: Python, requests, tenacity (retry/backoff), psycopg2
- **Silver**: Python, validação multi-agent com LLM
- **Gold**: Python, agregações em SQL/pandas
- **API**: NestJS + Swagger
- **Infra**: Docker, PostgreSQL, Railway

## Setup local

1. Copie `.env.example` para `.env` e preencha `COINGECKO_API_KEY` e `DATABASE_URL`
2. Suba o Postgres local: `docker compose up -d`
3. Crie o virtualenv e instale as dependências:
   ```
   python -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```
4. Rode a ingestão bronze:
   ```
   python -m bronze.crawler
   ```

## Status

- [x] Bronze layer (ingestão + retry/backoff)
- [ ] Silver layer (validação + enriquecimento)
- [ ] Gold layer (agregações)
- [ ] API (NestJS)
- [ ] Deploy (Docker + Railway)
- [ ] Documentação técnica (Dev.to + LinkedIn)
