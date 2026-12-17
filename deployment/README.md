
# Docker Deployment

## Requirements
- Docker Desktop
- Docker Compose

## Configuration
1. Create a `.env` file in the project root.
2. Configure DB_PASSWORD, SECRET_KEY and MYSQL_ROOT_PASSWORD.
3. Keep local DB_HOST=localhost.

Docker Compose overrides DB_HOST to db inside the web container.

## Start
```powershell
docker compose config --quiet
docker compose build
docker compose up -d
```

## Access
http://localhost:5000

## Check containers
```powershell
docker compose ps
docker compose logs web
docker compose logs db
```

## Stop
```powershell
docker compose down
```

Database data is stored in the mysql_data volume.
