import redis

# Pool de Conexão simples
r = redis.Redis(host='localhost', port=6379, db=0, decode_responses=True)

#Com a pool de conexão (produção)
pool = redis.ConnectionPool(
    host='localhost', port=6379, max_connections=10, decode_responses=True
)
r = redis.Redis(connection_pool=pool)

r.ping() # Retornar TRUE -> Conexão OK.