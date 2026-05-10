import json

from langchain_core.output_parsers import StrOutputParser
from langchain_google_genai import ChatGoogleGenerativeAI

from .prompts import GENERATE_PROMPT, GRADE_PROMPT, INTENT_PROMPT, REWRITE_PROMPT
from .retriever import retrieve_events
from .state import AgentState

_llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash-lite", temperature=0)


def parse_intent(state: AgentState) -> AgentState:
    chain = INTENT_PROMPT | _llm | StrOutputParser()
    try:
        parsed = json.loads(chain.invoke({"query": state["query"]}))
        return {
            **state,
            "zone_filter": parsed.get("zone_filter"),
            "time_window_hours": int(parsed.get("time_window_hours", 1)),
            "query": parsed.get("rephrased_query", state["query"]),
        }
    except Exception:
        return state


def retrieve(state: AgentState) -> AgentState:
    docs = retrieve_events(
        query=state["query"],
        zone_filter=state.get("zone_filter"),
        time_window_hours=state.get("time_window_hours", 1),
    )
    return {**state, "documents": docs}


def grade_documents(state: AgentState) -> AgentState:
    docs_text = "\n---\n".join(d.page_content for d in state["documents"])
    chain = GRADE_PROMPT | _llm | StrOutputParser()
    grade = chain.invoke({"query": state["query"], "docs": docs_text}).strip().lower()
    return {**state, "retrieval_grade": "relevant" if "relevant" in grade else "insufficient"}


def rewrite_query(state: AgentState) -> AgentState:
    chain = REWRITE_PROMPT | _llm | StrOutputParser()
    new_query = chain.invoke({"query": state["query"]})
    return {**state, "query": new_query, "rewrite_count": state.get("rewrite_count", 0) + 1}


def generate(state: AgentState) -> AgentState:
    context = "\n---\n".join(
        f"[{d.metadata.get('zone_id', '?')} | {d.metadata.get('window_start_ms', '?')}ms]\n{d.page_content}"
        for d in state["documents"]
    )
    chain = GENERATE_PROMPT | _llm | StrOutputParser()
    answer = chain.invoke({"query": state["query"], "context": context})
    return {**state, "generation": answer}


def route_after_grade(state: AgentState) -> str:
    if state["retrieval_grade"] == "relevant":
        return "generate"
    if state.get("rewrite_count", 0) >= 2:
        return "generate"
    return "rewrite"
