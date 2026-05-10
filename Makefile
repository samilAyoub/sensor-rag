.PHONY: install init-qdrant seed ingest api eval test lint

install:
	uv sync --all-extras

init-qdrant:
	uv run python -m scripts.init_qdrant_collection

seed:
	uv run python -m scripts.seed_mock_events

ingest:
	uv run python -m ingestion.consumer

api:
	uv run uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload

eval:
	uv run python -m eval.run_eval

test:
	uv run pytest tests/ -v

lint:
	uv run ruff check . && uv run ruff format --check .
