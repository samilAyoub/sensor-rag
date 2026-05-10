"""
Seed Qdrant with synthetic FusedSensorEvents matching the real pipeline schema.

Generates events that mirror what FusedEventSerializer.java produces —
the exact JSON structure from FusedSensorEvent.java, including the
double-encoded fusionSummaryJson string.

Usage:
    uv run python -m scripts.seed_mock_events          # 50 events (default)
    uv run python -m scripts.seed_mock_events --events 200
"""
import argparse
import json
import os
import random
import time

from dotenv import load_dotenv

load_dotenv()

from ingestion.embedder import SensorEmbedder  # noqa: E402
from ingestion.schema import FusedSensorEvent  # noqa: E402

ZONES = ["ZONE-A", "ZONE-B", "ZONE-C", "ZONE-D", "ZONE-E"]

# Realistic event rates per 30-second window (from pipeline docs):
# SAR 0.5 Hz → ~15 events, INFRARED 1 Hz → ~30, ACOUSTIC ~100 Hz → ~3000,
# EO 2 Hz → ~60, HSI 0.1 Hz → ~3
_SENSOR_RATES = {
    "SAR":      (10, 20),
    "INFRARED": (25, 35),
    "ACOUSTIC": (2500, 3500),
    "EO":       (55, 65),
    "HSI":      (2, 5),
}


def _make_summary_json(active_types: list[str]) -> str:
    entries = []
    for st in active_types:
        lo, hi = _SENSOR_RATES.get(st, (10, 50))
        entries.append(
            {
                "sensor_type": st,
                "event_count": random.randint(lo, hi),
                "mean_confidence": round(random.uniform(0.60, 0.99), 4),
            }
        )
    return json.dumps(entries)


def make_event(zone: str, window_start_ms: int) -> FusedSensorEvent:
    # Occasionally drop a modality to simulate sensor outages
    all_types = ["SAR", "INFRARED", "ACOUSTIC", "EO", "HSI"]
    active = [t for t in all_types if random.random() > 0.1]  # 10% dropout per sensor

    summary_json = _make_summary_json(active)
    total_events = sum(e["event_count"] for e in json.loads(summary_json))
    mean_confs = [e["mean_confidence"] for e in json.loads(summary_json)]
    aggregate_confidence = round(sum(mean_confs) / len(mean_confs), 4) if mean_confs else 0.0

    return FusedSensorEvent.model_validate(
        {
            "zoneId": zone,
            "windowStartMs": window_start_ms,
            "windowEndMs": window_start_ms + 30_000,
            "fusionTimestampMs": window_start_ms + 31_000,
            "aggregateConfidence": aggregate_confidence,
            "contributingEventCount": total_events,
            "activeSensorTypes": active,
            "fusionSummaryJson": summary_json,
        }
    )


def seed(n: int) -> None:
    embedder = SensorEmbedder(
        qdrant_host=os.getenv("QDRANT_HOST", "localhost"),
        qdrant_port=int(os.getenv("QDRANT_PORT", "6333")),
    )
    now_ms = int(time.time() * 1000)
    events = [
        make_event(
            zone=random.choice(ZONES),
            window_start_ms=now_ms - random.randint(0, 4 * 3600 * 1000),
        )
        for _ in range(n)
    ]
    total = embedder.upsert_batch(events)
    print(f"Seeded {total} mock events into Qdrant.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--events", type=int, default=50)
    args = parser.parse_args()
    seed(args.events)
