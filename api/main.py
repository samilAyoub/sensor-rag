from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, HTTPException  # noqa: E402

from agent.graph import agent  # noqa: E402
from api.models import QueryRequest, QueryResponse  # noqa: E402

app = FastAPI(
    title="Sensor RAG API",
    description="Natural-language queries over real-time heterogeneous sensor fusion events",
    version="0.1.0",
)


@app.post("/api/v1/query", response_model=QueryResponse)
async def query(req: QueryRequest) -> QueryResponse:
    try:
        result = agent.invoke(
            {
                "query": req.query,
                "zone_filter": req.zone_filter,
                "time_window_hours": req.time_window_hours,
                "documents": [],
                "generation": "",
                "retrieval_grade": "",
                "rewrite_count": 0,
            }
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return QueryResponse(
        answer=result["generation"],
        retrieval_grade=result["retrieval_grade"],
        rewrite_count=result.get("rewrite_count", 0),
        documents_used=len(result["documents"]),
        zone_filter_applied=result.get("zone_filter"),
    )


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "collection": "sensor_fused_events"}
