import os
import time

from langchain_core.documents import Document
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchValue, Range

COLLECTION = "sensor_fused_events"

# Module-level singletons — initialised lazily on first call so that importing
# this module in tests doesn't immediately require live services.
_client: QdrantClient | None = None
_embedder: GoogleGenerativeAIEmbeddings | None = None


def _get_client() -> QdrantClient:
    global _client
    if _client is None:
        _client = QdrantClient(
            host=os.getenv("QDRANT_HOST", "localhost"),
            port=int(os.getenv("QDRANT_PORT", "6333")),
            check_compatibility=False,
        )
    return _client


def _get_embedder() -> GoogleGenerativeAIEmbeddings:
    global _embedder
    if _embedder is None:
        _embedder = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")
    return _embedder


def retrieve_events(
    query: str,
    zone_filter: str | None,
    time_window_hours: int,
    k: int = 6,
) -> list[Document]:
    now_ms = int(time.time() * 1000)
    cutoff_ms = now_ms - (time_window_hours * 3600 * 1000)

    must = [FieldCondition(key="window_start_ms", range=Range(gte=cutoff_ms))]
    if zone_filter:
        must.append(FieldCondition(key="zone_id", match=MatchValue(value=zone_filter)))

    store = QdrantVectorStore(
        client=_get_client(),
        collection_name=COLLECTION,
        embedding=_get_embedder(),
        content_payload_key="page_content",
    )
    return store.similarity_search(query, k=k, filter=Filter(must=must))
