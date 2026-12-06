"""API request schemas validated with Pydantic."""

from pydantic import BaseModel, Field, field_validator


class InvestigateRequest(BaseModel):
    """Payload to initiate a new URL investigation."""

    url: str = Field(
        ...,
        min_length=1,
        max_length=2048,
        description="Target HTTP or HTTPS URL to investigate.",
    )

    @field_validator("url")
    @classmethod
    def strip_url(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("URL must not be empty.")
        return cleaned
