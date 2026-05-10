"""
Kafka → Qdrant ingestion consumer.

Consumes the fused-events topic produced by the Flink SensorFusionJob,
embeds each FusedSensorEvent as a prose document, and upserts to Qdrant.

Run as: uv run python -m ingestion.consumer
Requires: Heterogeneous-Sensor-Pipeline docker stack running on localhost:9092
"""
import json
import os
import time

from confluent_kafka import Consumer, KafkaError
from dotenv import load_dotenv

from .embedder import SensorEmbedder
from .schema import FusedSensorEvent

load_dotenv()

BATCH_SIZE = 10
FLUSH_INTERVAL_SECS = 15
RATE_LIMIT_BACKOFF_SECS = 30  # wait on 429 before retrying


def _flush_with_retry(embedder: SensorEmbedder, buffer: list[FusedSensorEvent]) -> int:
    """Flush buffer to Qdrant, retrying once on rate-limit errors."""
    try:
        return embedder.upsert_batch(buffer)
    except Exception as exc:
        if "429" in str(exc) or "RESOURCE_EXHAUSTED" in str(exc):
            print(f"Rate limit hit — backing off {RATE_LIMIT_BACKOFF_SECS}s then retrying...")
            time.sleep(RATE_LIMIT_BACKOFF_SECS)
            return embedder.upsert_batch(buffer)
        raise


def run() -> None:
    embedder = SensorEmbedder(
        qdrant_host=os.getenv("QDRANT_HOST", "localhost"),
        qdrant_port=int(os.getenv("QDRANT_PORT", "6333")),
    )

    consumer = Consumer(
        {
            "bootstrap.servers": os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"),
            "group.id": os.getenv("KAFKA_GROUP_ID", "rag-ingestion"),
            "auto.offset.reset": "latest",
            "enable.auto.commit": True,
        }
    )
    consumer.subscribe([os.getenv("KAFKA_TOPIC", "fused-events")])
    print("RAG ingestion consumer running — listening to fused-events...")

    buffer: list[FusedSensorEvent] = []
    last_flush = time.monotonic()

    try:
        while True:
            msg = consumer.poll(timeout=1.0)
            now = time.monotonic()

            if msg is not None and not msg.error():
                try:
                    raw = json.loads(msg.value().decode("utf-8"))
                    buffer.append(FusedSensorEvent.model_validate(raw))
                except Exception as exc:
                    print(f"Parse error: {exc}")
            elif msg is not None and msg.error().code() != KafkaError._PARTITION_EOF:
                print(f"Kafka error: {msg.error()}")

            should_flush = len(buffer) >= BATCH_SIZE or (
                buffer and now - last_flush >= FLUSH_INTERVAL_SECS
            )
            if should_flush:
                n = _flush_with_retry(embedder, buffer)
                print(f"Upserted {n} live events to Qdrant")
                buffer.clear()
                last_flush = now

    except KeyboardInterrupt:
        if buffer:
            _flush_with_retry(embedder, buffer)
        print("Consumer shut down.")
    finally:
        consumer.close()


if __name__ == "__main__":
    run()
