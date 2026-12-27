install:
	cd backend && uv sync --frozen
	cd frontend && pnpm install --frozen-lockfile
migrate:
	cd backend && uv run alembic upgrade head
api:
	cd backend && DEV_ORIGIN=http://127.0.0.1:3039 uv run uvicorn main:app --app-dir src --reload
web:
	cd frontend && pnpm dev -H 127.0.0.1 -p 3039
lint:
	cd backend && uv run ruff check src tests migrations format_sql.py && uv run python format_sql.py --check
	cd frontend && pnpm lint
format:
	cd backend && uv run ruff format src tests migrations format_sql.py && uv run python format_sql.py && uv run ruff format src migrations && uv run python format_sql.py
	cd frontend && pnpm format
format-check:
	cd backend && uv run ruff format --check src tests migrations format_sql.py && uv run python format_sql.py --check
	cd frontend && pnpm format:check
check: lint format-check
	cd backend && uv run mypy src
	cd frontend && pnpm check
test:
	cd backend && uv run pytest
e2e:
	cd frontend && pnpm exec playwright test
up:
	docker compose up -d --build
health:
	curl -fsS http://127.0.0.1:8080/api/v1/health
backup:
	mkdir -p backups
	umask 077; docker compose exec -T db pg_dump -U postgres -Fc > backups/v1-$$(date +%Y%m%d-%H%M%S).dump
restore:
	test -s "$(FILE)"
	docker compose exec -T db pg_restore -l < "$(FILE)" >/dev/null
	$(MAKE) backup
	docker compose stop backend backup
	docker compose exec -T db pg_restore --exit-on-error --single-transaction --clean --if-exists -U postgres -d postgres < "$(FILE)"
	docker compose start backend backup

.PHONY: deploy
deploy:
	@test "$$(git branch --show-current)" = main || { echo "Deploy from main only"; exit 1; }
	@changes=$$(git status --porcelain) && test -z "$$changes" || { echo "Clean the working tree before deploying"; exit 1; }
	git fetch origin refs/heads/main:refs/remotes/origin/main
	@test "$$(git rev-parse HEAD)" = "$$(git rev-parse origin/main)" || { echo "Update main to match origin/main before deploying"; exit 1; }
	docker compose up -d --build
