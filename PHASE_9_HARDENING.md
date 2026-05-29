"""
Phase 9 — Production Hardening.
SQLite → PostgreSQL migration guide.

All models use PostgreSQL-compatible syntax (no SQLite-specific types).
Switch DATABASE_URL to migrate.
"""

# DATABASE_URL examples

# Development (SQLite)
# DATABASE_URL=sqlite:////data/ieq.db

# Production (PostgreSQL)
# DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/ieq_prod
# DATABASE_URL=postgresql+asyncpg://user:password@db.example.com/ieq

# With pgvector extension for embeddings
# Extensions needed:
# CREATE EXTENSION IF NOT EXISTS vector;

# Then update embedding queries to use pgvector:
# SELECT * FROM document_chunks
# WHERE embedding <#> query_embedding < 0.1  -- cosine distance
# ORDER BY embedding <#> query_embedding
# LIMIT top_k;

# Schema migration
# 1. Export SQLite data to CSV
# 2. Create PostgreSQL schemas
# 3. Import CSV with psql COPY
# 4. Update DATABASE_URL in .env
# 5. Restart containers

# For large deployments:
# - Add read replicas
# - Enable connection pooling (pgBouncer)
# - Archive old conversations to cold storage
# - Redis persistence (AOF + RDB snapshots)

# S3 Storage Setup

# Store images + documents in MinIO (self-hosted S3)
# Configuration:
# - S3_BUCKET=ieq-storage
# - S3_ENDPOINT=minio:9000
# - S3_ACCESS_KEY=minioadmin
# - S3_SECRET_KEY=minioadmin

# Usage in code:
# from aioboto3 import Session
# async def upload_file(file_bytes, key):
#     async with Session().client("s3", endpoint_url=S3_ENDPOINT) as s3:
#         await s3.put_object(Bucket=S3_BUCKET, Key=key, Body=file_bytes)

# docker-compose additions for Phase 9:

"""
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: ieq
      POSTGRES_PASSWORD: change-me
      POSTGRES_DB: ieq_prod
    volumes:
      - postgres-data:/var/lib/postgresql/data
    ports:
      - "5432:5432"

  pgbouncer:
    image: edoburu/pgbouncer
    environment:
      DATABASE_URL: postgresql://ieq:change-me@postgres:5432/ieq_prod
      PGBOUNCER_POOL_MODE: transaction
      PGBOUNCER_MAX_CLIENT_CONN: 1000
    depends_on:
      - postgres

  minio:
    image: minio/minio:latest
    environment:
      MINIO_ROOT_USER: minioadmin
      MINIO_ROOT_PASSWORD: minioadmin
    volumes:
      - minio-data:/minio_data
    ports:
      - "9000:9000"
      - "9001:9001"
    command: server /minio_data --console-address ":9001"

  redis-sentinel:
    image: redis:7-alpine
    command: redis-server --sentinel /etc/redis/sentinel.conf
    volumes:
      - redis-sentinel-config:/etc/redis
      - redis-sentinel-data:/data

volumes:
  postgres-data:
  minio-data:
  redis-sentinel-data:
  redis-sentinel-config:
"""
