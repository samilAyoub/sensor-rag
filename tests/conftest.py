import json

import pytest


@pytest.fixture
def sample_fused_event_dict() -> dict:
    """
    Minimal valid FusedSensorEvent payload as Jackson serialises it from
    com.pipeline.model.FusedSensorEvent.
    """
    summary = [
        {"sensor_type": "SAR",      "event_count": 15,   "mean_confidence": 0.91},
        {"sensor_type": "INFRARED", "event_count": 30,   "mean_confidence": 0.87},
        {"sensor_type": "ACOUSTIC", "event_count": 3000, "mean_confidence": 0.84},
        {"sensor_type": "EO",       "event_count": 60,   "mean_confidence": 0.79},
        {"sensor_type": "HSI",      "event_count": 3,    "mean_confidence": 0.93},
    ]
    return {
        "zoneId": "ZONE-A",
        "windowStartMs": 1_700_000_000_000,
        "windowEndMs":   1_700_000_030_000,
        "fusionTimestampMs": 1_700_000_031_000,
        "aggregateConfidence": 0.868,
        "contributingEventCount": 3108,
        "activeSensorTypes": ["SAR", "INFRARED", "ACOUSTIC", "EO", "HSI"],
        "fusionSummaryJson": json.dumps(summary),
    }
