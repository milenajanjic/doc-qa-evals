from pydantic import BaseModel, Field


class Question(BaseModel):
    text: str = Field(min_length=3)
    document: str = Field(min_length=1)  # e.g. "3M_2018_10K"


class Citation(BaseModel):
    document: str
    page: int = Field(ge=1)
    passage: str


class Answer(BaseModel):
    text: str
    citations: list[Citation]
    model: str
    latency_ms: int
    cost_usd: float
    retrieved_pages: list[int] = []
    trace_id: str | None = None
