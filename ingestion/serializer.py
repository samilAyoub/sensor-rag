from datetime import datetime, timezone

from .schema import FusedSensorEvent, ModalitySummary

# Human-readable sensor type labels
_SENSOR_LABELS = {
    "SAR": "Synthetic Aperture Radar (SAR)",
    "INFRARED": "Infrared / thermal",
    "ACOUSTIC": "Acoustic",
    "EO": "Electro-Optical (EO)",
    "HSI": "Hyperspectral Imaging (HSI)",
    "LIDAR": "LiDAR",
}


def fused_event_to_text(event: FusedSensorEvent) -> str:
    """
    Convert a FusedSensorEvent to a rich prose document for embedding.

    The document captures zone identity, temporal context, aggregate
    confidence, contributing event volume, and per-modality breakdowns —
    the full informational content available after Flink fusion.
    """
    dt_start = datetime.fromtimestamp(
        event.window_start_ms / 1000, tz=timezone.utc
    ).isoformat()
    dt_end = datetime.fromtimestamp(
        event.window_end_ms / 1000, tz=timezone.utc
    ).isoformat()

    lines = [
        f"Sensor fusion report for operational zone {event.zone_id},"
        f" window {dt_start} to {dt_end}.",
        f"Aggregate fusion confidence: {event.aggregate_confidence:.3f}."
        f" Total contributing sensor events: {event.contributing_event_count}.",
        f"Active sensor modalities ({len(event.active_sensor_types)}):"
        f" {', '.join(event.active_sensor_types)}.",
    ]

    modalities = event.modality_summaries()
    if modalities:
        lines.append("Per-modality breakdown:")
        for m in modalities:
            label = _SENSOR_LABELS.get(m.sensor_type, m.sensor_type)
            lines.append(
                f"  {label}: {m.event_count} events,"
                f" mean confidence {m.mean_confidence:.3f}."
            )

    # Flag low-confidence modalities (potential sensor degradation)
    low_conf = [m for m in modalities if m.mean_confidence < 0.70]
    if low_conf:
        names = ", ".join(m.sensor_type for m in low_conf)
        lines.append(
            f"Low-confidence modalities detected (< 0.70): {names}."
            " Possible sensor degradation or environmental interference."
        )

    # Flag missing expected modalities (SAR, INFRARED, ACOUSTIC, EO, HSI)
    expected = {"SAR", "INFRARED", "ACOUSTIC", "EO", "HSI"}
    missing = expected - set(event.active_sensor_types)
    if missing:
        lines.append(
            f"Missing modalities in this window: {', '.join(sorted(missing))}."
        )

    return " ".join(lines)


def event_to_payload(event: FusedSensorEvent) -> dict:
    """Return Qdrant point payload used for metadata filtering."""
    modalities = event.modality_summaries()
    per_modality_confidence = {
        m.sensor_type.lower(): round(m.mean_confidence, 4) for m in modalities
    }
    return {
        "zone_id": event.zone_id,
        "window_start_ms": event.window_start_ms,
        "window_end_ms": event.window_end_ms,
        "fusion_timestamp_ms": event.fusion_timestamp_ms,
        "aggregate_confidence": event.aggregate_confidence,
        "contributing_event_count": event.contributing_event_count,
        "active_sensor_types": event.active_sensor_types,
        "active_sensor_count": len(event.active_sensor_types),
        **{f"confidence_{k}": v for k, v in per_modality_confidence.items()},
    }
