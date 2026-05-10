"""
Explicitly create the Qdrant collection without ingesting any data.
Useful for verifying Qdrant connectivity before running the full pipeline.

Usage:
    uv run python -m scripts.init_qdrant_collection
"""
import os

from dotenv import load_dotenv
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams

load_dotenv()

COLLECTION = "sensor_fused_events"
VECTOR_DIM = 3072  # gemini-embedding-001


def main() -> None:
    client = QdrantClient(
        host=os.getenv("QDRANT_HOST", "localhost"),
        port=int(os.getenv("QDRANT_PORT", "6333")),
    )
    existing = {c.name for c in client.get_collections().collections}
    if COLLECTION in existing:
        print(f"Collection '{COLLECTION}' already exists.")
        return
    client.create_collection(
        collection_name=COLLECTION,
        vectors_config=VectorParams(size=VECTOR_DIM, distance=Distance.COSINE),
    )
    print(f"Created collection '{COLLECTION}' (dim={VECTOR_DIM}, cosine).")


if __name__ == "__main__":
    main()
