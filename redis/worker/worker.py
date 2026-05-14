import json
import os
import time
from datetime import datetime, timezone

from redis import Redis

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
QUEUE_NAME = os.getenv("QUEUE_NAME", "fila:pedidos")

redis_client = Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    db=0,
    decode_responses=True,
)

print(f"Worker iniciado. Aguardando pedidos em {QUEUE_NAME}...")

while True:
    try:
        # BRPOP bloqueia até chegar um item na fila.
        fila, pedido_json = redis_client.brpop(QUEUE_NAME)
        pedido = json.loads(pedido_json)

        print(f"Processando pedido {pedido['id']} - {pedido['produto']} x{pedido['quantidade']}")
        time.sleep(3)  # simula processamento pesado em background

        pedido["status"] = "processado"
        pedido["processado_em"] = datetime.now(timezone.utc).isoformat()

        redis_client.hset("pedidos:processados", pedido["id"], json.dumps(pedido))
        redis_client.incr("contador:pedidos:processados")

        print(f"Pedido processado: {pedido['id']}")

    except Exception as erro:
        print(f"Erro no worker: {erro}")
        time.sleep(2)
