# Distributed Rate Limiter and API Gateway (FastAPI)

## 1. What we are building

A gateway that sits in front of your backend services. For each request it:

1. Identifies the client by API key.
2. Finds the matching route.
3. Checks that client's rate limit, shared across all gateway instances.
4. Forwards the request, or rejects it with `429 Too Many Requests`.
5. Records logs and metrics.

```
Client -> Nginx -> Gateway 1 / 2 / 3 -> users-service / orders-service
                        |
                      Redis (shared limit counters)
                        |
                   Prometheus -> Grafana
```

"Distributed" means a limit of 100 requests stays 100 even with three gateway instances. That is why the counters live in Redis and not in Python memory.

**Out of scope for version 1:** admin UI, OAuth, billing, Kubernetes.

## 2. Tech stack

| Need | Choice |
|---|---|
| Gateway | Python 3.12, FastAPI, Uvicorn |
| Proxying | httpx `AsyncClient` |
| Shared state | Redis 7, `redis.asyncio`, Lua script |
| Config | YAML + Pydantic |
| Tests | pytest, pytest-asyncio |
| Load tests | k6 |
| Metrics | prometheus-client, Grafana |
| Running it | Docker Compose, Nginx |

## 3. Folder structure

```
gateway/
  app/
    main.py          # app startup, shared clients
    config.py        # load and validate YAML
    auth.py          # API key check
    limiter.py       # calls the Lua script
    token_bucket.lua
    proxy.py         # forwards requests
    metrics.py
  services/          # two tiny FastAPI backends
  tests/
  load/test.js
  config.yaml
  docker-compose.yml
  nginx.conf
  README.md
```

## 4. Example config

```yaml
clients:
  - name: demo-free
    key_hash: "<sha256 of the API key>"
    plan: free
plans:
  free: { capacity: 10, refill_per_sec: 1 }
  pro:  { capacity: 100, refill_per_sec: 20 }
routes:
  - prefix: /users
    upstream: http://users-service:8000
    timeout_sec: 3
  - prefix: /orders
    upstream: http://orders-service:8000
    timeout_sec: 5
```

## 5. The core: token bucket

Each client has a bucket that holds up to `capacity` tokens and refills steadily. Each request takes one. An empty bucket means rejection.

Reading and updating the bucket must be one atomic step, or two instances can both spend the last token. A Lua script in Redis does this.

```lua
-- -- KEYS[1] = bucket key, ARGV[1] = capacity, ARGV[2] = refill per second
-- local cap, rate = tonumber(ARGV[1]), tonumber(ARGV[2])
-- local t = redis.call('TIME')
-- local now = tonumber(t[1]) + tonumber(t[2]) / 1000000

-- local d = redis.call('HMGET', KEYS[1], 'tokens', 'ts')
-- local tokens = tonumber(d[1]) or cap
-- local ts = tonumber(d[2]) or now
-- tokens = math.min(cap, tokens + math.max(0, now - ts) * rate)

-- local allowed = 0
-- if tokens >= 1 then
--   tokens = tokens - 1
--   allowed = 1
-- end

-- redis.call('HSET', KEYS[1], 'tokens', tokens, 'ts', now)
-- redis.call('EXPIRE', KEYS[1], math.ceil(cap / rate) + 1)

-- local retry = 0
-- if allowed == 0 then retry = math.ceil((1 - tokens) / rate) end
-- return {allowed, math.floor(tokens), retry}
-- ```

## 6. Build steps

Finish each step's check before moving on.

### Step 1: Skeleton
- [x] Create the repo, virtual environment and folder structure.
- [x] Add `GET /health`.
- [x] Write the two dummy services.
- **Done when:** all three apps run locally.

### Step 2: Reverse proxy
- [x] Load routes from `config.yaml` and validate them.
- [x] Forward method, path, query, headers and body with one shared `AsyncClient`.
- [x] Strip hop-by-hop headers such as `Connection` and `Transfer-Encoding`.
- [x] Return 404 for unknown routes, 502 if a service is down, 504 on timeout.
- **Done when:** GET and POST work through the gateway.

### Step 3: API key authentication
- [ ] Read `X-API-Key`, hash it and match it to a client.
- [ ] Return 401 for missing or wrong keys.
- [ ] Don't log keys or forward them to backends.
- **Done when:** only valid keys reach a service.

### Step 4: Rate limiting
- [ ] Run Redis and register the Lua script.
- [ ] Use the key `rl:{client}:{route}`.
- [ ] Return `X-RateLimit-Limit`, `X-RateLimit-Remaining`, and `Retry-After` on 429.
- **Done when:** a free client's 11th rapid request is rejected, and it recovers after waiting.

### Step 5: Go distributed
- [ ] Write Dockerfiles and `docker-compose.yml`.
- [ ] Run three gateway instances behind Nginx.
- [ ] Add an `X-Gateway-Instance` response header.
- **Done when:** requests hit different instances but share one limit.

### Step 6: Failure handling
- [ ] Set a short Redis timeout.
- [ ] Choose per route: fail open (allow) or fail closed (503) when Redis is down.
- [ ] Add a simple circuit breaker for unhealthy services.
- **Done when:** stopping Redis or a service gives predictable responses.

### Step 7: Observability
- [ ] Add JSON logs with a request ID.
- [ ] Expose `/metrics`: request count, rejections, latency, Redis errors.
- [ ] Scrape each instance directly and build a Grafana dashboard.
- [ ] Keep `/metrics` off the public Nginx port.
- **Done when:** you can watch rejections rise during a burst.

### Step 8: Tests
- [ ] Unit test config and authentication.
- [ ] Integration test the limiter against a real Redis.
- [ ] Send 100 concurrent requests with capacity 10 and near-zero refill; exactly 10 should pass.
- **Done when:** the tests pass in GitHub Actions.

### Step 9: Load test and document
- [ ] Run k6 with 1 and 3 instances.
- [ ] Record requests per second, p95 and p99 latency, and your machine specs.
- [ ] Write the README: diagram, setup, design choices, results, limitations.
- **Done when:** a stranger can run it with `docker compose up`.

## 7. Suggested schedule (part-time)

| Week | Steps |
|---|---|
| 1 | 1 to 3 |
| 2 | 4 and 5 |
| 3 | 6 and 7 |
| 4 | 8 and 9 |

## 8. Interview questions to prepare

- Why token bucket rather than fixed or sliding window?
- Why is a Lua script needed?
- What happens when Redis goes down?
- Is Redis a bottleneck, and how would you scale it?
- How much latency does the gateway add?

## 9. Later improvements

Sliding window as a second algorithm, live config reload, per-IP limits, response caching, cloud deployment.

## 10. Version 2

Start this only after version 1 works.

### Step 10: Add PostgreSQL
- [ ] Add PostgreSQL to Docker Compose.
- [ ] Design tables for plans, clients and API keys, with foreign keys, unique constraints and indexes.
- [ ] Use async SQLAlchemy, with Alembic for migrations.
- [ ] Store only hashed API keys.
- [ ] Move clients and plans out of `config.yaml`; routes can stay there.
- [ ] Use transactions when creating a client and its key together.
- **Done when:** a new client can be added to the database without restarting the gateway.

### Step 11: Cache lookups in Redis
- [ ] Check Redis first, then PostgreSQL on a cache miss.
- [ ] Set an expiry and clear the entry when a key or plan changes.
- [ ] Decide what happens if PostgreSQL is down.
- **Done when:** repeat requests don't query the database, and revoked keys stop working.

### Step 12: Publish real results
- [ ] Load test with one and three instances using the same settings.
- [ ] Put throughput, p95 and p99 latency, and machine specs in the README.
- [ ] Compare cached and uncached lookups.
- **Done when:** every number in the README can be reproduced.

### Step 13: Know your code
- [ ] Explain the Lua script line by line without notes.
- [ ] Stop Redis, then PostgreSQL, and explain what you see.
- [ ] Explain your table design, indexes and cache expiry choice.
- [ ] Review any AI-written code until you can change it yourself.
- **Done when:** you can walk someone through a request from start to finish.
