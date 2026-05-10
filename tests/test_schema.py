import json

import pytest
from pydantic import ValidationError

from ingestion.schema import FusedSensorEvent, ModalitySummary


def test_fused_event_when_valid_jackson_payload_parses_correctly(sample_fused_event_dict):
    event = FusedSensorEvent.model_validate(sample_fused_event_dict)
    assert event.zone_id == "ZONE-A"
    assert event.window_start_ms == 1_700_000_000_000
    assert event.aggregate_confidence == pytest.approx(0.868)
    assert event.contributing_event_count == 3108
    assert event.active_sensor_types == ["SAR", "INFRARED", "ACOUSTIC", "EO", "HSI"]


def test_fused_event_when_missing_zone_raises_validation_error(sample_fused_event_dict):
    del sample_fused_event_dict["zoneId"]
    with pytest.raises(ValidationError, match="zoneId"):
        FusedSensorEvent.model_validate(sample_fused_event_dict)


def test_modality_summaries_when_valid_fusion_json_returns_typed_list(sample_fused_event_dict):
    event = FusedSensorEvent.model_validate(sample_fused_event_dict)
    summaries = event.modality_summaries()
    assert len(summaries) == 5
    assert all(isinstance(s, ModalitySummary) for s in summaries)
    sar = next(s for s in summaries if s.sensor_type == "SAR")
    assert sar.event_count == 15
    assert sar.mean_confidence == pytest.approx(0.91)


def test_modality_summaries_when_fusion_json_malformed_raises(sample_fused_event_dict):
    sample_fused_event_dict["fusionSummaryJson"] = "not-json"
    event = FusedSensorEvent.model_validate(sample_fused_event_dict)
    with pytest.raises(Exception):
        event.modality_summaries()


def test_fused_event_when_active_types_partial_subset_parses(sample_fused_event_dict):
    sample_fused_event_dict["activeSensorTypes"] = ["SAR", "ACOUSTIC"]
    event = FusedSensorEvent.model_validate(sample_fused_event_dict)
    assert event.active_sensor_types == ["SAR", "ACOUSTIC"]
