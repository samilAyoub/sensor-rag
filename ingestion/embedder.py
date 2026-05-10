import uuid

from langchain_google_genai import GoogleGenerativeAIEmbeddings
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from .schema import FusedSensorEvent
from .serializer import event_to_payload, fused_event_to_text

COLLECTION = "sensor_fused_events"
VECTOR_DIM = 3072  # gemini-embedding-001


class SensorEmbedder:
    def __init__(self, qdrant_host: str, qdrant_port: int) -> None:
        self.qdrant = QdrantClient(host=qdrant_host, port=qdrant_port, check_compatibility=False)
        self.embedder = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        existing = {c.name for c in self.qdrant.get_collections().collections}
        if COLLECTION not in existing:
            self.qdrant.create_collection(
                collection_name=COLLECTION,
                vectors_config=VectorParams(size=VECTOR_DIM, distance=Distance.COSINE),
            )
            print(f"Created Qdrant collection '{COLLECTION}'")

    def upsert_batch(self, events: list[FusedSensorEvent]) -> int:
        texts = [fused_event_to_text(e) for e in events]
        payloads = [event_to_payload(e) for e in events]
        vectors = self.embedder.embed_documents(texts)

        points = [
            PointStruct(
                id=str(uuid.uuid4()),
                vector=vec,
                # page_content is the key langchain-qdrant uses to reconstruct Documents
                payload={"page_content": text, **metadata},
            )
            for vec, text, metadata in zip(vectors, texts, payloads)
        ]
        self.qdrant.upsert(collection_name=COLLECTION, points=points)
        return len(points)
