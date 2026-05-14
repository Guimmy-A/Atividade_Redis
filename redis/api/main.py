import json
import os
import time
import uuid
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Request, Response
from redis import Redis

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "30"))
RATE_LIMIT_MAX = int(os.getenv("RATE_LIMIT_MAX", "10"))
RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))
QUEUE_NAME = os.getenv("QUEUE_NAME", "fila:pedidos")

redis_client = Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    db=0,
    decode_responses=True,
)

app = FastAPI(title="Redis Cache + Fila + Contador")


def get_client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def apply_rate_limit(ip: str) -> dict:
    key = f"rate_limit:{ip}"
    current = redis_client.incr(key)

    if current == 1:
        redis_client.expire(key, RATE_LIMIT_WINDOW_SECONDS)

    ttl = redis_client.ttl(key)

    if current > RATE_LIMIT_MAX:
        raise HTTPException(
            status_code=429,
            detail={
                "erro": "Rate limit excedido",
                "limite": RATE_LIMIT_MAX,
                "janela_segundos": RATE_LIMIT_WINDOW_SECONDS,
                "tente_novamente_em_segundos": ttl,
            },
        )

    return {
        "ip": ip,
        "requests_na_janela": current,
        "limite": RATE_LIMIT_MAX,
        "ttl_segundos": ttl,
    }


@app.middleware("http")
async def contador_e_rate_limit(request: Request, call_next):
    ip = get_client_ip(request)

    redis_client.incr("contador:requisicoes:total")
    redis_client.incr(f"contador:requisicoes:ip:{ip}")

    if request.url.path not in {"/", "/health"}:
        apply_rate_limit(ip)

    response = await call_next(request)
    return response


@app.get("/")
def home():
    return {
        "mensagem": "API Redis rodando",
        "endpoints": [
            "GET /cache/{item_id}",
            "POST /pedidos",
            "GET /contadores",
            "GET /rate-limit/status",
            "GET /health",
        ],
    }


@app.get("/health")
def health():
    redis_client.ping()
    return {"status": "ok", "redis": "conectado"}


@app.get("/cache/{item_id}")
def buscar_item_com_cache(item_id: int, response: Response):
    cache_key = f"cache:item:{item_id}"
    inicio = time.perf_counter()

    cached = redis_client.get(cache_key)
    if cached:
        response.headers["X-Cache"] = "HIT"
        dados = json.loads(cached)
        dados["latencia_ms"] = round((time.perf_counter() - inicio) * 1000, 2)
        return dados

    # Simula uma consulta lenta ao banco/API externa.
    time.sleep(2)
    dados = {
        "id": item_id,
        "nome": f"Produto {item_id}",
        "preco": round(20 + item_id * 1.75, 2),
        "gerado_em": datetime.now(timezone.utc).isoformat(),
        "cache_ttl_segundos": CACHE_TTL_SECONDS,
    }

    redis_client.setex(cache_key, CACHE_TTL_SECONDS, json.dumps(dados))
    response.headers["X-Cache"] = "MISS"
    dados["latencia_ms"] = round((time.perf_counter() - inicio) * 1000, 2)
    return dados


@app.post("/pedidos")
def criar_pedido(produto: str, quantidade: int = 1):
    if quantidade <= 0:
        raise HTTPException(status_code=400, detail="quantidade deve ser maior que zero")

    pedido = {
        "id": str(uuid.uuid4()),
        "produto": produto,
        "quantidade": quantidade,
        "criado_em": datetime.now(timezone.utc).isoformat(),
        "status": "pendente",
    }

    redis_client.lpush(QUEUE_NAME, json.dumps(pedido))

    return {
        "mensagem": "Pedido enviado para a fila",
        "fila": QUEUE_NAME,
        "pedido": pedido,
    }


@app.get("/contadores")
def contadores(request: Request):
    ip = get_client_ip(request)
    total = int(redis_client.get("contador:requisicoes:total") or 0)
    por_ip = int(redis_client.get(f"contador:requisicoes:ip:{ip}") or 0)

    return {
        "total_requisicoes": total,
        "seu_ip": ip,
        "requisicoes_do_seu_ip": por_ip,
    }


@app.get("/rate-limit/status")
def status_rate_limit(request: Request):
    ip = get_client_ip(request)
    key = f"rate_limit:{ip}"
    return {
        "ip": ip,
        "usadas_na_janela": int(redis_client.get(key) or 0),
        "limite": RATE_LIMIT_MAX,
        "ttl_segundos": redis_client.ttl(key),
    }
