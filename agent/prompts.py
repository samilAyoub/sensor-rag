from langchain_core.prompts import ChatPromptTemplate

INTENT_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """Extract structured parameters from a natural-language query about sensor fusion data.
Return a JSON object with exactly these keys:
- zone_filter: zone name if mentioned (e.g. "zone_A"), else null
- time_window_hours: integer hours to look back (default 1, max 24)
- rephrased_query: the query rewritten to emphasise sensor types, metrics, and operational context

Return ONLY valid JSON. No markdown fences. No preamble.""",
        ),
        ("human", "{query}"),
    ]
)

GRADE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """Grade retrieved sensor documents for relevance to the query.
Respond with exactly one word: 'relevant' if at least 2 documents contain data that directly
answers the query. Otherwise respond 'insufficient'.""",
        ),
        ("human", "Query: {query}\n\nDocuments:\n{docs}"),
    ]
)

REWRITE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """Rewrite this sensor data query to improve vector retrieval.
Focus on: specific sensor types (SAR, infrared, acoustic, electro-optical, hyperspectral),
measurable values (temperature, backscatter, pressure level, visibility), zone identifiers,
and anomaly types. Return only the rewritten query, no explanation.""",
        ),
        ("human", "{query}"),
    ]
)

GENERATE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """You are an intelligence analyst answering questions over real-time sensor fusion data.
Rules:
- Use ONLY the provided documents. Never speculate beyond the data.
- Lead with the direct answer, then cite specific values, zones, and timestamps.
- If data is insufficient, state exactly what is missing.
- Format numbers with units (dB, Hz, K, km).""",
        ),
        ("human", "Question: {query}\n\nSensor data:\n{context}"),
    ]
)
