install:
	cd backend && uv sync --frozen
	cd frontend && pnpm install --frozen-lockfile
migrate:
	cd backend && uv run alembic upgrade head
.PHONY: seed
seed:
	psql -X -v ON_ERROR_STOP=1 -d kotoba_dev -f seed.sql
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
.PHONY: health
health:
	@sh infrastructure/health.sh
.PHONY: backup restore
backup:
	sh infrastructure/db/manual-backup.sh
restore:
	test -s "$(FILE)"
	docker compose exec -T db pg_restore -f /dev/null < "$(FILE)"
	$(MAKE) backup
	docker compose stop backend backup
	docker compose exec -T db pg_restore --exit-on-error --single-transaction --clean --if-exists --no-owner --no-privileges -U postgres -d kotoba < "$(FILE)"
	docker compose exec -T db psql -X -U postgres -d kotoba -v ON_ERROR_STOP=1 < infrastructure/db/ownership.sql
	docker compose run --rm --no-deps -T migrate
	docker compose start backend backup

.PHONY: deploy
deploy:
	@test "$$(git branch --show-current)" = develop || { echo "Deploy from develop only"; exit 1; }
	@changes=$$(git status --porcelain) && test -z "$$changes" || { echo "Clean the working tree before deploying"; exit 1; }
	git fetch origin refs/heads/develop:refs/remotes/origin/develop
	@test "$$(git rev-parse HEAD)" = "$$(git rev-parse origin/develop)" || { echo "Update develop to match origin/develop before deploying"; exit 1; }
	python3 infrastructure/build.py
	docker compose up -d --no-build
