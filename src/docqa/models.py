from pydantic import BaseModel, Field


class Question(BaseModel):
    text: str = Field(min_length=3)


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
