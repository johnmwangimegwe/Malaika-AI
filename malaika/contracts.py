"""Small, strict contracts make routing and output validation explicit."""
from dataclasses import dataclass, field, asdict
from typing import Literal
from pydantic import BaseModel, ConfigDict

Language = Literal['en', 'sw']
Topic = Literal['start','contacts','purpose','nutrition','supplements','nausea','danger','preparation','unknown']

class Intent(BaseModel):
    """Advisory model classification; never the final route."""
    model_config = ConfigDict(extra='forbid', strict=True)
    scope: Literal['anc','unrelated','mixed','uncertain']
    topic: Topic
    urgency: Literal['possible','uncertain','not_reported']
    personal_request: bool
    reported_concern: bool
    query: str

class Draft(BaseModel):
    """Gemini selects reviewed information units instead of inventing claims."""
    model_config = ConfigDict(extra='forbid', strict=True)
    evidence_sufficient: bool
    source_ids: list[str]

@dataclass
class Context:
    """Store only an educational topic and an unresolved urgency flag."""
    topic: str = 'unknown'
    urgent_pending: bool = False

@dataclass
class Response:
    """Only this Python-owned object is rendered by the user interface."""
    route: str
    status: str
    answer: str
    language: str
    safety_message: str
    sources: list[dict] = field(default_factory=list)
    retrieved: list[dict] = field(default_factory=list)
    path: str = 'local'
    latency_ms: float = 0.0
    mixed: bool = False
    embedding_sha256: str | None = None

    def as_dict(self):
        return asdict(self)
