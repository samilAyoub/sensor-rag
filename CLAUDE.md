# sensor-rag — Claude project config

## What this project is

Real-time CRAG (Corrective RAG) agent over heterogeneous sensor fusion events.
Companion to Heterogeneous-Sensor-Pipeline (Kafka + Flink stack).

Data flow:
  Kafka fused-events → SensorEmbedder → Qdrant
  User query → LangGraph CRAG agent → FastAPI

## Stack

- Python 3.11+, uv for package management
- LangChain + LangGraph for agent orchestration
- langchain-google-genai: Gemini 2.5-flash-lite (LLM) + gemini-embedding-001 (embeddings)
- Qdrant 1.14.0 for vector storage (local Docker)
- FastAPI + uvicorn for the API layer
- confluent-kafka for Kafka consumption
- pytest for tests

## Key architectural decisions

**Prose serialization over raw JSON**
FusedSensorEvents are converted to natural language prose before embedding.
Raw JSON produces semantically poor vectors. The serializer lives in
`ingestion/serializer.py` — do not change the prose format without re-seeding
Qdrant (existing vectors will lose alignment).

**Payload key must be `page_content`**
QdrantVectorStore (langchain-qdrant) reconstructs Document objects by looking
for exactly this key in the point payload. Changing it breaks retrieval silently.

**`check_compatibility=False` on all QdrantClient instances**
Client 1.17.x vs server 1.14.0 version mismatch — this flag suppresses the
incompatibility check. Required in both `ingestion/embedder.py` and
`agent/retriever.py`.

**Lazy singletons in agent/retriever.py**
`_client` and `_embedder` are module-level None, initialized on first call.
This prevents live service connections on import — critical for tests.

**VECTOR_DIM = 3072**
gemini-embedding-001 outputs 3072-dim vectors. The Qdrant collection was created
with this dimension. Do not change without dropping and recreating the collection.

**Module invocation: `python -m module.path`**
All Makefile targets use `-m` invocation (not `python path/to/file.py`).
Relative imports inside packages require this. Never change to direct file paths.

**Zone ID format: `ZONE-A` through `ZONE-E`**
Uppercase with hyphen. Flink produces this format. Tests, eval set, and seed
script all use this format. Do not use `zone_A` or `zone-a`.

**Kafka consumer offset reset: `latest`**
Consumer is set to `auto.offset.reset: latest` to avoid replaying backlogs.
If you need to reprocess historical events, reset the group offsets manually:
  kafka-consumer-groups --reset-offsets --to-latest --group rag-ingestion

## File structure

```
ingestion/
  schema.py      # FusedSensorEvent Pydantic model — camelCase Jackson aliases
  serializer.py  # event -> prose text + payload dict
  embedder.py    # SensorEmbedder: embed_documents() + upsert to Qdrant
  consumer.py    # Kafka consumer loop, batch=10, flush=15s, 429 backoff

agent/
  state.py       # AgentState TypedDict
  prompts.py     # INTENT / GRADE / REWRITE / GENERATE prompt templates
  retriever.py   # retrieve_events() with zone + time Qdrant filters
  nodes.py       # parse_intent, retrieve, grade_documents, rewrite_query, generate
  graph.py       # LangGraph CRAG graph compiled to `agent`

api/
  models.py      # QueryRequest, QueryResponse Pydantic models
  main.py        # FastAPI app, /api/v1/query, /health

scripts/
  seed_mock_events.py        # 50 synthetic events, no Kafka needed
  init_qdrant_collection.py  # create collection without ingesting

eval/
  eval_set.json  # 7 ground-truth QA pairs (ZONE-A..E format)
  run_eval.py    # LangSmith evaluate() harness

tests/
  conftest.py         # sample_fused_event_dict fixture
  test_schema.py      # FusedSensorEvent parsing
  test_serializer.py  # prose generation + payload structure
```

## FusedSensorEvent schema (from Flink/Jackson)

```json
{
  "zoneId": "ZONE-C",
  "windowStartMs": 1700000000000,
  "windowEndMs":   1700000030000,
  "fusionTimestampMs": 1700000031000,
  "aggregateConfidence": 0.87,
  "contributingEventCount": 215,
  "activeSensorTypes": ["SAR", "INFRARED", "ACOUSTIC", "EO", "HSI"],
  "fusionSummaryJson": "[{\"sensor_type\":\"SAR\",\"event_count\":15,\"mean_confidence\":0.91},...]"
}
```

`fusionSummaryJson` is double-encoded — a JSON array serialized as a string.
Parse with `json.loads()` twice (the model's `modality_summaries()` handles this).

## Running the system

```bash
cp .env.example .env       # add GOOGLE_API_KEY
docker compose up -d       # Qdrant on :6333
uv sync --all-extras
make seed                  # 50 synthetic events
make api                   # http://localhost:8000/docs
make test                  # 10 tests, all pass
make ingest                # live Kafka consumer (needs pipeline running)
```

## Testing conventions

- Framework: pytest only
- No mocking of Qdrant or Gemini — tests cover schema + serializer only (pure functions)
- Fixtures in conftest.py — never repeat setup in test functions
- Use ZONE-A format in all test fixtures and eval data

## Environment variables

GOOGLE_API_KEY         — required, Gemini API
LANGCHAIN_API_KEY      — optional, LangSmith
LANGCHAIN_TRACING_V2   — optional, default false
QDRANT_HOST            — default localhost
QDRANT_PORT            — default 6333
KAFKA_BOOTSTRAP_SERVERS — default localhost:9092
KAFKA_GROUP_ID         — default rag-ingestion
KAFKA_TOPIC            — default fused-events
