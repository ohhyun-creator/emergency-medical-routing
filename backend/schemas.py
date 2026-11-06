"""Public request contract. No credentials or environment-file access."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator
from medical_field_definitions import SEVERE_FIELDS

class LocationContext(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    source: Literal["browser_geolocation", "region"]
    accuracy_m: float | None = Field(default=None, ge=0, le=500)
    position_age_seconds: float = Field(default=0, ge=0, le=120)

class RecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    needs_emergency_bed: bool = True
    needs_icu: bool = False
    needs_general_inpatient: bool = False
    needs_surgery_resources: bool = False
    selected_procedures: list[str] = Field(default_factory=list, max_length=28)
    traffic_delay: bool = False
    location_context: LocationContext | None = None

    @field_validator("selected_procedures")
    @classmethod
    def procedures(cls, values):
        if any(code not in SEVERE_FIELDS for code in values):
            raise ValueError("Unknown procedure")
        return list(dict.fromkeys(values))

    def engine_input(self):
        return self.model_dump(exclude={"traffic_delay", "location_context"})

    @field_validator("location_context")
    @classmethod
    def gps_accuracy_required(cls, value):
        if value and value.source == "browser_geolocation" and value.accuracy_m is None:
            raise ValueError("GPS accuracy is required")
        return value
