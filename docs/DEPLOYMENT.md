# Deployment

`docker-compose.prod.yml` runs the app behind Caddy, which creates and renews the HTTPS
certificate. Only ports 80 and 443 are open.

1. Get a Linux server with Docker and at least 2 GB of memory, and point a domain name at it.
2. Clone the repository there and create the settings:

   ```bash
   cp .env.example .env     # fill POSTGRES_PASSWORD, JWT_SECRET and SITE_ADDRESS
   chmod 600 .env
   ```

3. Start and check it:

   ```bash
   docker compose -f docker-compose.prod.yml up --build -d
   scripts/smoke_test.sh https://your-domain
   ```

Database changes are applied when the API starts.

**Back up** the database every day and copy the file to another place:

```bash
docker compose -f docker-compose.prod.yml exec -T db pg_dump -U insightai insightai | gzip > backup.sql.gz
```

**Update:** `git pull`, then repeat step 3.

Keep one API process: rate limits are held in memory. For more, move them to Redis first.
