"""Entity model for extracted entities in TriageResult."""

from pydantic import BaseModel, ConfigDict, field_validator

from ..validation.validators import non_empty_str_validator
from .enums import EntityType, EntitySource


class Entity(BaseModel):
    """An extracted entity with type, value, and provenance source.

    The source field preserves whether the entity came from the customer's
    complaint text or from system-provided case context.
    """

    model_config = ConfigDict(
        extra="forbid",
    )

    type: EntityType
    value: str
    source: EntitySource

    @field_validator("value", mode="before")
    @classmethod
    def validate_value(cls, v: str) -> str:
        """Ensure entity value is non-empty and not whitespace-only."""
        return non_empty_str_validator(v)