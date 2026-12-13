.PHONY: up up-lite down logs keygen backup

keygen:
	@echo "SECRET_KEY=$$(openssl rand -hex 32)"
	@echo "MASTER_KEY=$$(openssl rand -hex 32)"
	@echo "POSTGRES_PASSWORD=$$(openssl rand -hex 16)"

up:
	docker compose --profile full up -d --build

up-lite:
	docker compose -f docker-compose.yml -f docker-compose.lite.yml up -d --build

down:
	docker compose --profile full down

logs:
	docker compose logs -f api worker

backup:
	./scripts/backup.sh
