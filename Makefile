.PHONY: install run migrate revision test lint fmt typecheck

install:
	pip install -e ".[dev]"

run:
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

migrate:
	alembic upgrade head

revision:
	alembic revision --autogenerate -m "$(m)"

test:
	pytest

lint:
	ruff check app tests

fmt:
	ruff format app tests

typecheck:
	mypy app
