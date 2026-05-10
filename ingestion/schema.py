"""
Pydantic models matching the exact JSON emitted by FusedEventSerializer.java.

Jackson's default naming strategy produces camelCase field names from the
FusedSensorEvent getters. The fusionSummaryJson field is a double-encoded
JSON string — a JSON array serialised to a string field within the outer JSON.
"""
import json
from typing import Any

from pydantic import BaseModel, Field, field_validator


class ModalitySummary(BaseModel):
    """One entry in the parsed fusionSummaryJson array."""

    sensor_type: str      # "SAR" | "INFRARED" | "ACOUSTIC" | "EO" | "HSI"
    event_count: int
    mean_confidence: float


class FusedSensorEvent(BaseModel):
    """
    Matches com.pipeline.model.FusedSensorEvent as serialised by
    com.pipeline.serialization.FusedEventSerializer (Jackson ObjectMapper).
    """

    zone_id: str = Field(alias="zoneId")
    window_start_ms: int = Field(alias="windowStartMs")
    window_end_ms: int = Field(alias="windowEndMs")
    fusion_timestamp_ms: int = Field(alias="fusionTimestampMs")
    aggregate_confidence: float = Field(alias="aggregateConfidence")
    contributing_event_count: int = Field(alias="contributingEventCount")
    active_sensor_types: list[str] = Field(alias="activeSensorTypes")
    fusion_summary_json: str = Field(alias="fusionSummaryJson")

    model_config = {"populate_by_name": True}

    def modality_summaries(self) -> list[ModalitySummary]:
        """Parse the double-encoded fusionSummaryJson string into typed objects."""
        raw: list[dict[str, Any]] = json.loads(self.fusion_summary_json)
        return [ModalitySummary.model_validate(item) for item in raw]
