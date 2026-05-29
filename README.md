# IEQ Command Center — Deployment Guide

## Requirements

- Docker + Docker Compose on the home server
- LM Studio running on `localhost:1234`
- SwarmUI running on `localhost:7801`
- Tailscale installed on the server

## Setup

```bash
# 1. Clone and configure
cp .env.example .env
# Edit .env — set IEQ_SECRET_KEY and optionally LM_STUDIO_TOKEN / SWARMUI_TOKEN

# 2. Deploy
docker compose up -d

# 3. Access
# Local:     http://localhost
# Tailscale: http://<hostname>.ts.net (see HTTPS section below)
```

## HTTPS via Tailscale (required for PWA install on iOS)

```bash
# On the server:
tailscale cert <hostname>.ts.net

# Copy certs
cp ~/.local/share/tailscale/certs/<hostname>.ts.net.crt ./nginx/certs/fullchain.pem
cp ~/.local/share/tailscale/certs/<hostname>.ts.net.key ./nginx/certs/privkey.pem

# In .env:
PUBLIC_HOST=https://<hostname>.ts.net
ALLOWED_ORIGINS=https://<hostname>.ts.net

# In nginx/nginx.conf — uncomment the HTTPS blocks and HTTP→HTTPS redirect

docker compose restart nginx
```

## LM Studio & SwarmUI — keep localhost-only

LM Studio and SwarmUI should remain bound to `127.0.0.1`.
IEQ is the only service that needs to be reachable externally.
`docker-compose.yml` uses `network_mode: host` for the backend
so it can reach localhost services directly.

## Updating

```bash
git pull
docker compose up -d --build
```
