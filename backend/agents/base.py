from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Trace:
    """One agent action. visibility='claimant' traces may be shown to claimants
    and must carry only a 'message' key; everything else is 'admin'."""

    agent: str
    action: str
    detail: dict[str, Any] = field(default_factory=dict)
    visibility: str = "admin"


@dataclass
class AgentOutput:
    data: Any
    traces: list[Trace] = field(default_factory=list)
