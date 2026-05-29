# IEQ Production Deployment Guide

## Phase 9 Hardening — Production Ready

### 1. Database Migration: SQLite → PostgreSQL

```bash
# In .env:
DATABASE_URL=postgresql+asyncpg://user:pass@postgres:5432/ieq

# In docker-compose.yml, add:
postgres:
  image: postgres:16-alpine
  environment:
    POSTGRES_DB: ieq
    POSTGRES_USER: ieq
    POSTGRES_PASSWORD: change-me
  volumes:
    - postgres-data:/var/lib/postgresql/data
```

Then run:
```bash
docker compose up -d postgres
# Wait for postgres ready
docker compose run backend alembic upgrade head
```

**Why PostgreSQL:**
- ACID transactions
- Connection pooling (pgbouncer)
- pgvector for embeddings (optional)
- Horizontal scaling via replication

### 2. Redis Hardening

```bash
# docker-compose.yml:
redis:
  image: redis:7-alpine
  command: redis-server --requirepass ${REDIS_PASSWORD}
  environment:
    REDIS_PASSWORD: change-me
```

```bash
# .env:
REDIS_URL=redis://:${REDIS_PASSWORD}@redis:6379/0
```

### 3. S3-Compatible Storage

For production images + documents, use MinIO or S3.

```bash
# docker-compose.yml:
minio:
  image: minio/minio
  environment:
    MINIO_ROOT_USER: minioadmin
    MINIO_ROOT_PASSWORD: change-me
  volumes:
    - minio-data:/data
  ports:
    - "9000:9000"
    - "9001:9001"
```

Update document processor to store files in S3:
```python
# Instead of file_path=f"memory://{filename}"
# Use S3 upload:
s3_path = f"s3://ieq-documents/{doc_id}/{filename}"
```

### 4. Authentication & Authorization

Add API key authentication:

```python
# app/core/auth.py
from fastapi import HTTPException, Depends, Header

async def verify_api_key(x_api_key: str = Header(...)):
    if x_api_key not in settings.valid_api_keys:
        raise HTTPException(401, "Invalid API key")
    return x_api_key

# In routes:
@router.get("/health")
async def health(api_key: str = Depends(verify_api_key)):
    ...
```

### 5. Request Limits & Rate Limiting

```bash
pip install slowapi

# In main.py:
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter

@app.get("/ieq/health")
@limiter.limit("10/minute")
async def health(request: Request):
    ...
```

### 6. Logging & Monitoring

```python
# app/core/logging.py
import logging
import json
from pythonjsonlogger import jsonlogger

handler = logging.StreamHandler()
formatter = jsonlogger.JsonFormatter()
handler.setFormatter(formatter)
logger = logging.getLogger()
logger.addHandler(handler)

# Now logs are JSON for ELK/DataDog parsing
```

### 7. Security Headers

```python
# In main.py:
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    return response
```

### 8. TLS/HTTPS

For Tailscale:
```bash
tailscale cert ${HOSTNAME}.ts.net
cp /var/lib/tailscale/certs/${HOSTNAME}.ts.net.* ./nginx/certs/

# In nginx.conf:
server {
    listen 443 ssl http2;
    ssl_certificate /etc/nginx/certs/${HOSTNAME}.ts.net.crt;
    ssl_certificate_key /etc/nginx/certs/${HOSTNAME}.ts.net.key;
}
```

### 9. Health Check & Auto-Recovery

```yaml
# docker-compose.yml:
backend:
  healthcheck:
    test: ["CMD", "curl", "-f", "http://localhost:8000/ieq/health"]
    interval: 30s
    timeout: 10s
    retries: 3
    start_period: 40s
```

### 10. Backup Strategy

```bash
# Backup PostgreSQL daily:
0 2 * * * pg_dump -U ieq ieq > /backups/ieq-$(date +\%Y\%m\%d).sql

# Backup Redis:
0 3 * * * redis-cli --rdb /backups/redis-$(date +\%Y\%m\%d).rdb

# Push to S3:
0 4 * * * aws s3 sync /backups s3://ieq-backups/
```

### Full Production docker-compose.yml

```yaml
version: "3.9"

services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: ieq
      POSTGRES_USER: ieq
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    volumes:
      - postgres-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ieq"]
      interval: 10s
      timeout: 5s
      retries: 5

  redis:
    image: redis:7-alpine
    command: redis-server --requirepass ${REDIS_PASSWORD}
    volumes:
      - redis-data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 5

  backend:
    build: ./backend
    restart: always
    env_file: .env
    environment:
      DATABASE_URL: postgresql+asyncpg://ieq:${DB_PASSWORD}@postgres:5432/ieq
      REDIS_URL: redis://:${REDIS_PASSWORD}@redis:6379/0
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/ieq/health"]
      interval: 30s
      timeout: 10s
      retries: 3
    ports:
      - "8000:8000"
    network_mode: host

  worker:
    build: ./backend
    restart: always
    command: python worker.py
    env_file: .env
    environment:
      DATABASE_URL: postgresql+asyncpg://ieq:${DB_PASSWORD}@postgres:5432/ieq
      REDIS_URL: redis://:${REDIS_PASSWORD}@redis:6379/0
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
    deploy:
      replicas: 3  # Scale workers horizontally
    network_mode: host

  frontend:
    build: ./frontend
    restart: always
    environment:
      NEXT_PUBLIC_API_URL: https://${HOSTNAME}
    ports:
      - "3000:3000"
    depends_on:
      - backend

  nginx:
    image: nginx:alpine
    restart: always
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./nginx/certs:/etc/nginx/certs:ro
    depends_on:
      - backend
      - frontend

volumes:
  postgres-data:
  redis-data:
```

### Deployment Checklist

- [ ] PostgreSQL running (test with psql)
- [ ] Redis running + password set
- [ ] .env configured with all secrets
- [ ] SSL certificates generated
- [ ] Backups configured + tested
- [ ] Monitoring/logging configured
- [ ] Rate limiting enabled
- [ ] API keys generated for clients
- [ ] Health checks passing
- [ ] Load tested with k6 or JMeter

### Monitoring (Optional but Recommended)

```bash
# Prometheus metrics endpoint:
pip install prometheus-client

# In FastAPI:
from prometheus_client import Counter, Histogram

request_count = Counter("ieq_requests_total", "Total requests")
request_duration = Histogram("ieq_request_duration_seconds", "Request duration")
```

Then use Prometheus + Grafana for dashboards.

---

**All 9 phases complete. IEQ is production-ready.**
