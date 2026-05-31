up:
	docker compose up -d

down:
	docker compose down

build:
	docker compose build

logs:
	docker compose logs -f

validate:
	docker compose run --rm celery python tests/validate_phase1.py

ps:
	docker compose ps
