from datetime import datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field


class Thought(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    text: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    source: Literal["voice", "bulk_import"] = "voice"
    themes: list[str] = Field(default_factory=list)
    embedding: list[float] = Field(default_factory=list)


class ThoughtPublic(BaseModel):
    id: str
    text: str
    created_at: datetime
    source: Literal["voice", "bulk_import"]
    themes: list[str]


class Edge(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    source_id: str
    target_id: str
    relationship: str
    similarity: float
    created_at: datetime = Field(default_factory=datetime.utcnow)


class ThemeSummary(BaseModel):
    theme: str
    count: int


class MetaTheme(BaseModel):
    name: str
    description: str
    member_themes: list[str]
    thought_count: int


class GraphResponse(BaseModel):
    nodes: list[ThoughtPublic]
    edges: list[Edge]
    thought_count: int = 0
    unique_theme_count: int = 0
    theme_mention_count: int = 0


class ThoughtCreate(BaseModel):
    text: str
    source: Literal["voice", "bulk_import"] = "voice"


class BulkThoughtCreate(BaseModel):
    text: str


class SettingsResponse(BaseModel):
    model: str
    similarity_threshold: float
    top_k_candidates: int


class SettingsUpdate(BaseModel):
    model: str | None = None
    similarity_threshold: float | None = None
    top_k_candidates: int | None = None


class WSEvent(BaseModel):
    type: Literal["node_added", "edge_added", "graph_cleared"]
    payload: dict
