.PHONY: install ingest api eval test lint seed

install:
	uv sync --all-extras

seed:
	uv run python scripts/seed_mock_events.py

init-qdrant:
	uv run python scripts/init_qdrant_collection.py

ingest:
	uv run python ingestion/consumer.py

api:
	uv run uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload

eval:
	uv run python eval/run_eval.py

test:
	uv run pytest tests/ -v

lint:
	uv run ruff check . && uv run ruff format --check .
