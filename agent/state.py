from typing import TypedDict

from langchain_core.documents import Document


class AgentState(TypedDict):
    query: str
    zone_filter: str | None
    time_window_hours: int
    documents: list[Document]
    generation: str
    retrieval_grade: str  # "relevant" | "insufficient"
    rewrite_count: int
