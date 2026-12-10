"""Strict transport contracts; no persistence or I/O."""

from typing import Optional, Literal
from pydantic import BaseModel, Field, ConfigDict


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Credentials(Strict):
    email: str = Field(
        min_length=3, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$"
    )
    password: str = Field(min_length=12, max_length=128)
    name: str = Field(default="", max_length=100)


class LoginCredentials(Credentials):
    password: str = Field(min_length=1, max_length=128)


class Name(Strict):
    name: str = Field(min_length=1, max_length=100, pattern=r"^[^\x00-\x1f\x7f]+$")


class Asset(Name):
    type: Literal[
        "Local computer",
        "Virtual machine",
        "Server",
        "Local application",
        "Local HTTP service",
    ] = "Local computer"
    environment: str = Field(default="development", max_length=100)
    criticality: Literal["low", "medium", "high", "critical"] = "medium"
    authorization: str = Field(min_length=5, max_length=500)
    owner: str = Field(default="", max_length=100)
    archived: bool = False


class Enrollment(Strict):
    asset_id: int


class ProcessObservation(Strict):
    pid: int = Field(ge=0)
    name: str = Field(max_length=256)
    cpu_percent: Optional[float] = Field(default=None, ge=0)
    memory_percent: Optional[float] = Field(default=None, ge=0, le=100)
    status: Optional[str] = Field(default=None, max_length=64)


class HostObservation(Strict):
    hostname: str = Field(max_length=253)
    operating_system: str = Field(max_length=256)
    architecture: str = Field(max_length=64)
    per_core: list[float] = Field(default_factory=list, max_length=1024)
    processes: list[ProcessObservation] = Field(default_factory=list, max_length=100)
    interfaces: dict[str, bool] = Field(default_factory=dict, max_length=100)
    errors: list[dict[str, str]] = Field(default_factory=list, max_length=20)


class Sample(Strict):
    timestamp: float
    values: dict[str, Optional[float]] = Field(max_length=64)
    observations: Optional[HostObservation] = None


class Ingestion(Strict):
    batch_id: str = Field(min_length=1, max_length=100)
    samples: list[Sample] = Field(min_length=1, max_length=120)


class Monitor(Name):
    asset_id: int
    url: str = Field(max_length=500)
    method: Literal["GET", "HEAD"] = "GET"
    expected_status: int = Field(default=200, ge=100, le=599)
    interval: int = Field(default=30, ge=5, le=86400)
    timeout: float = Field(default=3, ge=0.1, le=10)
    enabled: bool = True
    authorization: str = Field(min_length=5, max_length=500)


class Rule(Name):
    asset_id: int
    metric: Literal[
        "cpu_percent",
        "memory_percent",
        "disk_percent",
        "agent_timeout",
        "service_unavailable",
    ]
    monitor_id: Optional[int] = None
    threshold: float = Field(default=80, ge=0, le=86400)
    operator: Literal[">", ">=", "<", "<="] = ">"
    duration: int = Field(default=0, ge=0, le=86400)
    severity: Literal["informational", "warning", "high", "critical"] = "warning"
    enabled: bool = True
    description: str = Field(default="", max_length=500)


class Recipient(Strict):
    email: str = Field(
        max_length=254, pattern=r"^[A-Za-z0-9.!#$%&\x27*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+$"
    )
    authorized: Literal[True]


class Policy(Name):
    recipient_id: int
    template_id: Optional[int] = None
    severities: list[Literal["informational", "warning", "high", "critical"]] = Field(
        min_length=1, max_length=4
    )
    enabled: bool = True
