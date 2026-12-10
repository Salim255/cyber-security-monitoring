"""Validated profile preferences shared by API and local UI."""

from pydantic import BaseModel, ConfigDict, Field
from typing import Literal


class Preferences(BaseModel):
    model_config = ConfigDict(extra="forbid")
    theme: Literal["dark", "light"] = "dark"
    refresh_seconds: int = Field(default=5, ge=5, le=300)


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=100)
