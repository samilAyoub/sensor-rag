# sensor-rag

Real-time Retrieval-Augmented Generation over heterogeneous sensor fusion events.

Companion to [Heterogeneous-Sensor-Pipeline](https://github.com/samilAyoub/Heterogeneous-Sensor-Pipeline) — consumes the `fused-events` Kafka topic produced by the Flink `SensorFusionJob`, embeds each event as a prose document into Qdrant, and exposes a CRAG agent via FastAPI.

---

## Architecture

```mermaid
flowchart TD
    subgraph Pipeline["Heterogeneous-Sensor-Pipeline"]
        SAR[SAR Producer]
        IR[INFRARED Producer]
        AC[ACOUSTIC Producer]
        EO[EO Producer]
        HSI[HSI Producer]
        Kafka[("Kafka\nsar/infrared/acoustic/eo/hsi-events")]
        Flink["Flink SensorFusionJob\n15s tumbling windows"]

        SAR & IR & AC & EO & HSI -->|raw sensor events| Kafka
        Kafka -->|raw topics| Flink
        Flink -->|fused-events| Kafka
    end

    subgraph Ingestion["sensor-rag / Ingestion"]
        Consumer["Kafka Consumer\ngroup: rag-ingestion"]
        Embedder["SensorEmbedder\nbatch=10, flush=15s"]
        Qdrant[("Qdrant\nsensor_fused_events\n3072-dim cosine")]

        Consumer -->|FusedSensorEvent| Embedder
        Embedder -->|upsert vector + payload| Qdrant
    end

    subgraph Agent["sensor-rag / CRAG Agent"]
        PI[parse_intent]
        RET[retrieve]
        GR[grade_docs]
        RW["rewrite_query\nmax 2x"]
        GEN[generate]

        PI -->|rephrased query| RET
        RET -->|6 documents| GR
        GR -->|relevant| GEN
        GR -->|insufficient| RW
        RW -->|better query| RET
    end

    Gemini["Gemini API\ngemini-embedding-001 · gemini-2.5-flash-lite"]
    API["FastAPI\nPOST /api/v1/query"]
    User((User))

    Kafka -->|reads fused-events| Consumer
    Embedder --->|embed_documents| Gemini
    RET --->|similarity_search k=6| Qdrant
    PI & GR & RW & GEN --->|LLM calls| Gemini
    User -->|query| API
    API -->|invoke agent| PI
    GEN -->|answer| API
    API -->|response| User
```

Full architecture diagrams (system overview + CRAG detail) in `docs/sensor-rag-architecture.excalidraw`.

---

## Stack

| Layer | Technology |
|---|---|
| Vector DB | Qdrant 1.14.0 |
| Embeddings | `gemini-embedding-001` (3072 dims) |
| LLM | `gemini-2.5-flash-lite` |
| Agent framework | LangGraph |
| LLM wrappers | LangChain + langchain-google-genai |
| Tracing | LangSmith (optional) |
| API | FastAPI + uvicorn |
| Kafka client | confluent-kafka |
| Package manager | uv |

---

## Prerequisites

- Python >= 3.11
- [uv](https://docs.astral.sh/uv/)
- Docker + Docker Compose
- [Heterogeneous-Sensor-Pipeline](https://github.com/samilAyoub/Heterogeneous-Sensor-Pipeline) running on `localhost:9092`
- Google Gemini API key (free at aistudio.google.com)

---

## Quickstart

```bash
# 1. Clone and configure
git clone https://github.com/samilAyoub/sensor-rag
cd sensor-rag
cp .env.example .env
# fill in GOOGLE_API_KEY in .env

# 2. Install dependencies
uv sync --all-extras

# 3. Start Qdrant
docker compose up -d

# 4. Seed synthetic events (no Kafka required)
make seed

# 5. Start the API
make api
# -> http://localhost:8000/docs
```

To ingest live events from Kafka (requires Heterogeneous-Sensor-Pipeline running):

```bash
make ingest
```

---

## Usage

```bash
curl -X POST http://localhost:8000/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "which zones had degraded sensors in the last hour?",
    "time_window_hours": 1
  }'
```

With zone filter:

```bash
curl -X POST http://localhost:8000/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "what sensor modalities were active?",
    "zone_filter": "ZONE-C",
    "time_window_hours": 2
  }'
```

Response:

```json
{
  "answer": "In ZONE-C over the last 2 hours, all 5 modalities were active...",
  "retrieval_grade": "relevant",
  "rewrite_count": 0,
  "documents_used": 6,
  "zone_filter_applied": "ZONE-C"
}
```

---

## Make targets

| Command | Description |
|---|---|
| `make install` | Install dependencies via uv |
| `make seed` | Seed 50 synthetic events into Qdrant (no Kafka needed) |
| `make init-qdrant` | Create Qdrant collection only (no data) |
| `make ingest` | Start live Kafka consumer |
| `make api` | Start FastAPI on :8000 with hot reload |
| `make test` | Run pytest suite |
| `make eval` | Run LangSmith evaluation harness |

---

## How it works

### Ingestion

Each `FusedSensorEvent` from Kafka is:

1. Parsed from Jackson camelCase JSON into a Pydantic model
2. Serialized to prose text (`ingestion/serializer.py`) — captures zone, time window, aggregate confidence, per-modality breakdowns, and flags low-confidence (< 0.70) or missing modalities
3. Embedded via `gemini-embedding-001` into a 3072-dim vector
4. Upserted to Qdrant with a metadata payload containing `zone_id`, `window_start_ms`, per-modality confidence scores, etc.

Prose is used instead of raw JSON because embedding models are trained on natural language — raw JSON produces semantically poor vectors that hurt retrieval quality.

### CRAG Agent

The agent follows a Corrective RAG pattern:

```
parse_intent → retrieve → grade_docs ── relevant ──> generate → END
                  ^              |
                  └── rewrite ── insufficient (max 2 rewrites)
```

- **parse_intent**: LLM extracts `zone_filter`, `time_window_hours`, and rephrases the query using sensor terminology for better retrieval
- **retrieve**: embeds rephrased query, pre-filters Qdrant by time window + zone, cosine similarity search (k=6)
- **grade_docs**: LLM reads query + all 6 docs, returns `relevant` if at least 2 directly answer the query
- **rewrite**: LLM rewrites query with more specific sensor/anomaly terms, loops back (max 2x)
- **generate**: LLM answers using only retrieved documents — cites specific zones, timestamps, and confidence values

---

## Project structure

```
sensor-rag/
├── ingestion/
│   ├── schema.py       # FusedSensorEvent Pydantic model (camelCase aliases)
│   ├── serializer.py   # FusedSensorEvent -> prose text + Qdrant payload
│   ├── embedder.py     # SensorEmbedder: batch embed + upsert
│   └── consumer.py     # Kafka consumer loop (batch=10, flush=15s)
├── agent/
│   ├── state.py        # AgentState TypedDict
│   ├── prompts.py      # LangChain prompt templates
│   ├── retriever.py    # Qdrant retrieval with time + zone filters
│   ├── nodes.py        # LangGraph node functions
│   └── graph.py        # CRAG graph definition
├── api/
│   ├── models.py       # QueryRequest / QueryResponse schemas
│   └── main.py         # FastAPI app
├── scripts/
│   ├── seed_mock_events.py        # synthetic data seed
│   └── init_qdrant_collection.py  # collection setup only
├── eval/
│   ├── eval_set.json   # 7 ground-truth QA pairs
│   └── run_eval.py     # LangSmith evaluate() harness
├── tests/
│   ├── conftest.py
│   ├── test_schema.py
│   └── test_serializer.py
└── docs/
    └── sensor-rag-architecture.excalidraw
```

---

## Environment variables

| Variable | Required | Description |
|---|---|---|
| `GOOGLE_API_KEY` | yes | Gemini API key |
| `LANGCHAIN_API_KEY` | optional | LangSmith tracing |
| `LANGCHAIN_TRACING_V2` | optional | Enable LangSmith (`true`/`false`) |
| `QDRANT_HOST` | optional | Default: `localhost` |
| `QDRANT_PORT` | optional | Default: `6333` |
| `KAFKA_BOOTSTRAP_SERVERS` | optional | Default: `localhost:9092` |
| `KAFKA_GROUP_ID` | optional | Default: `rag-ingestion` |
| `KAFKA_TOPIC` | optional | Default: `fused-events` |
