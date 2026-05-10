from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    query: str
    zone_filter: str | None = None
    time_window_hours: int = Field(default=1, ge=1, le=24)


class QueryResponse(BaseModel):
    answer: str
    retrieval_grade: str
    rewrite_count: int
    documents_used: int
    zone_filter_applied: str | None
