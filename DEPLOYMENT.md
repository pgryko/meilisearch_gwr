# GWR Microservice Deployment Guide

## Overview

This guide covers deploying the Swiss Building Registry (GWR) microservice in production using Docker Compose with:
- **uvicorn** (ASGI server for async Django)
- **nginx** (reverse proxy with rate limiting)
- **PostgreSQL/PostGIS** (spatial database)
- **Meilisearch** (full-text search)
- **Redis** (caching and Celery broker)
- **Celery** (background task processing)

## Prerequisites

- Docker & Docker Compose v2+
- Domain name with DNS configured
- SSL certificates (Let's Encrypt recommended)
- At least 4GB RAM, 2 CPU cores

## Quick Start

### 1. Clone and Configure

```bash
# Clone repository
git clone <repository-url>
cd meilisearch_gwr

# Create production environment file
cp .env.prod.example .env.prod

# Edit with secure values
nano .env.prod
```

### 2. Generate Secure Keys

```bash
# Generate Django secret key
openssl rand -base64 32

# Generate Meilisearch master key
openssl rand -base64 32
```

### 3. Configure Environment

Edit `.env.prod` with your values:

```env
SECRET_KEY=<generated-key>
ALLOWED_HOSTS=your-domain.com
CSRF_TRUSTED_ORIGINS=https://your-domain.com
POSTGRES_PASSWORD=<secure-password>
MEILI_MASTER_KEY=<generated-key>
```

### 4. SSL Certificates (Optional but Recommended)

For Let's Encrypt:

```bash
# Create directories
mkdir -p certbot/conf certbot/www

# Get initial certificate (replace with your domain)
docker run -it --rm \
  -v $(pwd)/certbot/conf:/etc/letsencrypt \
  -v $(pwd)/certbot/www:/var/www/certbot \
  certbot/certbot certonly --webroot \
  --webroot-path=/var/www/certbot \
  -d your-domain.com
```

Then uncomment the HTTPS server block in `nginx/conf.d/default.conf`.

### 5. Deploy

```bash
# Build and start all services
docker compose -f docker-compose.prod.yml up -d --build

# Run database migrations
docker compose -f docker-compose.prod.yml exec web uv run python manage.py migrate

# Create superuser (optional)
docker compose -f docker-compose.prod.yml exec web uv run python manage.py createsuperuser
```

### 6. Import GWR Data

```bash
# Download and import GWR data
docker compose -f docker-compose.prod.yml exec web uv run python manage.py import_gwr

# Index buildings in Meilisearch
docker compose -f docker-compose.prod.yml exec web uv run python manage.py reindex_buildings
```

## Architecture

```
                    ┌─────────────┐
                    │   nginx     │ :80/:443
                    │ (rate limit)│
                    └──────┬──────┘
                           │
              ┌────────────┼────────────┐
              │            │            │
       ┌──────▼──────┐ ┌───▼───┐ ┌──────▼──────┐
       │   uvicorn   │ │static │ │  /api/v1/   │
       │  (Django)   │ │ files │ │  rate limit │
       └──────┬──────┘ └───────┘ └──────┬──────┘
              │                         │
    ┌─────────┼─────────┬───────────────┤
    │         │         │               │
┌───▼───┐ ┌───▼───┐ ┌───▼───┐     ┌─────▼─────┐
│PostGIS│ │ Redis │ │Celery │     │Meilisearch│
└───────┘ └───────┘ └───────┘     └───────────┘
```

## Service Configuration

### uvicorn (Web Server)

Production settings in `Dockerfile.prod`:
- 4 workers (adjust based on CPU cores: `2 * cores + 1`)
- uvloop for async performance
- httptools for HTTP parsing

### nginx (Reverse Proxy)

Rate limiting zones:
- **API**: 10 requests/second per IP
- **Search**: 30 requests/second per IP

### Resource Limits

| Service     | Memory Limit | Memory Reserved |
|-------------|--------------|-----------------|
| web         | 1GB          | 512MB           |
| db          | 2GB          | 1GB             |
| meilisearch | 2GB          | 1GB             |
| redis       | 512MB        | 256MB           |
| celery      | 512MB        | 256MB           |

## Monitoring

### Health Checks

```bash
# Basic health check
curl http://localhost/api/v1/buildings/health/

# Detailed health check (includes dependency status)
curl http://localhost/api/v1/buildings/health/?detailed=true
```

### Logs

```bash
# View all logs
docker compose -f docker-compose.prod.yml logs -f

# View specific service
docker compose -f docker-compose.prod.yml logs -f web

# View nginx access logs
docker compose -f docker-compose.prod.yml exec nginx tail -f /var/log/nginx/access.log
```

### Metrics

Consider adding:
- Prometheus metrics endpoint
- Grafana dashboards
- Sentry for error tracking

## Maintenance

### Database Backup

```bash
# Backup
docker compose -f docker-compose.prod.yml exec db \
  pg_dump -U gwr gwr > backups/gwr_$(date +%Y%m%d_%H%M%S).sql

# Restore
docker compose -f docker-compose.prod.yml exec -T db \
  psql -U gwr gwr < backups/gwr_backup.sql
```

### Update GWR Data

The GWR data is updated quarterly. To refresh:

```bash
# Re-import data
docker compose -f docker-compose.prod.yml exec web \
  uv run python manage.py import_gwr --force

# Re-index search
docker compose -f docker-compose.prod.yml exec web \
  uv run python manage.py reindex_buildings
```

Or set up automatic imports via Celery Beat (configured in Django admin).

### SSL Certificate Renewal

```bash
# Renew certificates
docker run -it --rm \
  -v $(pwd)/certbot/conf:/etc/letsencrypt \
  -v $(pwd)/certbot/www:/var/www/certbot \
  certbot/certbot renew

# Reload nginx
docker compose -f docker-compose.prod.yml exec nginx nginx -s reload
```

## Scaling

### Horizontal Scaling

For higher traffic:

```yaml
# In docker-compose.prod.yml
services:
  web:
    deploy:
      replicas: 3
```

### Meilisearch Scaling

For larger datasets (>10M documents), consider Meilisearch Cloud or dedicated instance with more memory.

## Troubleshooting

### Common Issues

**502 Bad Gateway**
```bash
# Check if web service is running
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs web
```

**Database Connection Issues**
```bash
# Check database health
docker compose -f docker-compose.prod.yml exec db pg_isready -U gwr
```

**Search Not Working**
```bash
# Check Meilisearch health
curl http://localhost:7700/health

# Re-index if needed
docker compose -f docker-compose.prod.yml exec web \
  uv run python manage.py reindex_buildings
```

## Security Checklist

- [ ] Changed default passwords
- [ ] Generated secure SECRET_KEY
- [ ] Generated secure MEILI_MASTER_KEY
- [ ] SSL certificates configured
- [ ] Firewall configured (only 80/443 exposed)
- [ ] Regular backups scheduled
- [ ] Log rotation configured
- [ ] Security headers enabled (via nginx)
