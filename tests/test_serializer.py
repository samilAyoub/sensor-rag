import pytest

from ingestion.schema import FusedSensorEvent
from ingestion.serializer import event_to_payload, fused_event_to_text


@pytest.fixture
def event(sample_fused_event_dict) -> FusedSensorEvent:
    return FusedSensorEvent.model_validate(sample_fused_event_dict)


def test_fused_event_to_text_when_all_modalities_present_mentions_all(event):
    text = fused_event_to_text(event)
    for modality in ["SAR", "INFRARED", "ACOUSTIC", "EO", "HSI"]:
        assert modality in text, f"Expected '{modality}' in serialised text"


def test_fused_event_to_text_when_zone_provided_includes_zone(event):
    text = fused_event_to_text(event)
    assert "ZONE-A" in text


def test_fused_event_to_text_when_all_modalities_confident_no_low_conf_warning(event):
    text = fused_event_to_text(event)
    assert "Low-confidence" not in text


def test_fused_event_to_text_when_low_confidence_modality_flags_it(sample_fused_event_dict):
    import json
    summary = json.loads(sample_fused_event_dict["fusionSummaryJson"])
    summary[0]["mean_confidence"] = 0.55  # SAR below threshold
    sample_fused_event_dict["fusionSummaryJson"] = json.dumps(summary)
    event = FusedSensorEvent.model_validate(sample_fused_event_dict)
    text = fused_event_to_text(event)
    assert "Low-confidence" in text
    assert "SAR" in text


def test_fused_event_to_text_when_missing_modality_flags_it(sample_fused_event_dict):
    sample_fused_event_dict["activeSensorTypes"] = ["SAR", "INFRARED"]
    import json
    summary = [
        {"sensor_type": "SAR",      "event_count": 15, "mean_confidence": 0.91},
        {"sensor_type": "INFRARED", "event_count": 30, "mean_confidence": 0.87},
    ]
    sample_fused_event_dict["fusionSummaryJson"] = json.dumps(summary)
    event = FusedSensorEvent.model_validate(sample_fused_event_dict)
    text = fused_event_to_text(event)
    assert "Missing modalities" in text
    assert "ACOUSTIC" in text


def test_event_to_payload_when_valid_event_returns_filterable_fields(event):
    payload = event_to_payload(event)
    assert payload["zone_id"] == "ZONE-A"
    assert payload["window_start_ms"] == 1_700_000_000_000
    assert payload["aggregate_confidence"] == pytest.approx(0.868)
    assert payload["contributing_event_count"] == 3108
    assert payload["active_sensor_count"] == 5


def test_event_to_payload_when_valid_event_includes_per_modality_confidence(event):
    payload = event_to_payload(event)
    assert "confidence_sar" in payload
    assert payload["confidence_sar"] == pytest.approx(0.91)
    assert "confidence_acoustic" in payload
