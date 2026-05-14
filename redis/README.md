# Redis com Docker — Cache, Fila, Contadores e Rate Limiting

Projeto dividido em 4 fases:

- **Fase 01 — Ambiente:** `docker-compose.yml` com três serviços: Redis, API FastAPI e Worker, todos na mesma rede `redis-net`.
- **Fase 02 — Cache:** endpoint FastAPI usando Redis como cache com TTL de 30 segundos e header `X-Cache: HIT/MISS`.
- **Fase 03 — Fila:** API produz pedidos com `LPUSH` e Worker consome com `BRPOP` em background.
- **Fase 04 — Contador e rate limiting:** contadores com `INCR` e limite de requisições por IP.

## Estrutura

```text
redis/
├── docker-compose.yml
├── api/
│   ├── Dockerfile
│   ├── main.py
│   └── requirements.txt
├── worker/
│   ├── Dockerfile
│   ├── worker.py
│   └── requirements.txt
├── exemplo_conexao.py
└── README.md
```

## Como executar

No terminal, dentro da pasta `redis`:

```bash
docker compose up --build
```

A API ficará em:

```text
http://localhost:8000
```

Documentação automática do FastAPI:

```text
http://localhost:8000/docs
```

## Fase 01 — Ambiente

O `docker-compose.yml` sobe:

- `redis`: banco Redis com persistência AOF.
- `api`: aplicação FastAPI exposta na porta `8000`.
- `worker`: consumidor da fila Redis.

Todos usam a rede compartilhada `redis-net`.

## Fase 02 — Cache com TTL de 30 segundos

Teste o endpoint:

```bash
curl -i http://localhost:8000/cache/1
```

Na primeira chamada, a resposta demora cerca de 2 segundos e retorna:

```text
X-Cache: MISS
```

Chamando novamente antes de 30 segundos:

```bash
curl -i http://localhost:8000/cache/1
```

A resposta vem mais rápida e retorna:

```text
X-Cache: HIT
```

Depois de 30 segundos, o cache expira e volta a ser `MISS`.

## Fase 03 — Fila com produtor/consumidor

A API produz pedidos usando `LPUSH`:

```bash
curl -X POST "http://localhost:8000/pedidos?produto=Notebook&quantidade=2"
```

O Worker consome bloqueando com `BRPOP` e processa em background.

Para ver os logs do worker:

```bash
docker compose logs -f worker
```

## Fase 04 — Contadores e Rate Limiting

A API conta requisições com `INCR`:

```bash
curl http://localhost:8000/contadores
```

Status do limite por IP:

```bash
curl http://localhost:8000/rate-limit/status
```

Configuração padrão no `docker-compose.yml`:

```yaml
RATE_LIMIT_MAX: 10
RATE_LIMIT_WINDOW_SECONDS: 60
```

Ou seja: no máximo 10 requisições por IP a cada 60 segundos.

Quando passar do limite, a API retorna HTTP `429`.

## Comandos úteis do Redis

Entrar no Redis pelo Docker:

```bash
docker exec -it redis-dev redis-cli
```

Ver chaves:

```redis
KEYS *
```

Ver TTL de um cache:

```redis
TTL cache:item:1
```

Ver tamanho da fila:

```redis
LLEN fila:pedidos
```

Ver pedidos processados:

```redis
HGETALL pedidos:processados
```

Ver contador total:

```redis
GET contador:requisicoes:total
```

## Encerrar

```bash
docker compose down
```

Para apagar também o volume do Redis:

```bash
docker compose down -v
```
