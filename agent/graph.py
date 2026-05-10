from langgraph.graph import END, StateGraph

from .nodes import (
    generate,
    grade_documents,
    parse_intent,
    retrieve,
    rewrite_query,
    route_after_grade,
)
from .state import AgentState


def build_graph():
    g = StateGraph(AgentState)

    g.add_node("parse_intent", parse_intent)
    g.add_node("retrieve", retrieve)
    g.add_node("grade", grade_documents)
    g.add_node("rewrite", rewrite_query)
    g.add_node("generate", generate)

    g.set_entry_point("parse_intent")
    g.add_edge("parse_intent", "retrieve")
    g.add_edge("retrieve", "grade")
    g.add_conditional_edges(
        "grade",
        route_after_grade,
        {"generate": "generate", "rewrite": "rewrite"},
    )
    g.add_edge("rewrite", "retrieve")
    g.add_edge("generate", END)

    return g.compile()


agent = build_graph()
