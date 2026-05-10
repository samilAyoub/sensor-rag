"""
Run LangSmith evaluation against the ground-truth eval set.

Usage:
    uv run python -m eval.run_eval
"""
import json
import os

from dotenv import load_dotenv

load_dotenv()

from langsmith import Client  # noqa: E402
from langsmith.evaluation import evaluate  # noqa: E402

from agent.graph import agent  # noqa: E402

ls_client = Client()
DATASET_NAME = "sensor-rag-eval-v1"


def predict(inputs: dict) -> dict:
    result = agent.invoke(
        {
            "query": inputs["input"],
            "zone_filter": None,
            "time_window_hours": 2,
            "documents": [],
            "generation": "",
            "retrieval_grade": "",
            "rewrite_count": 0,
        }
    )
    return {"answer": result["generation"], "retrieval_grade": result["retrieval_grade"]}


def keyword_coverage_evaluator(run, example) -> dict:
    answer = run.outputs.get("answer", "").lower()
    expected: list[str] = example.outputs.get("expected_contains", [])
    hits = [kw for kw in expected if kw.lower() in answer]
    score = len(hits) / len(expected) if expected else 0.0
    return {"key": "keyword_coverage", "score": score}


def main() -> None:
    eval_path = os.path.join(os.path.dirname(__file__), "eval_set.json")
    with open(eval_path) as f:
        examples = json.load(f)

    try:
        ls_client.read_dataset(dataset_name=DATASET_NAME)
        print(f"Using existing dataset '{DATASET_NAME}'")
    except Exception:
        dataset = ls_client.create_dataset(dataset_name=DATASET_NAME)
        ls_client.create_examples(
            inputs=[{"input": e["input"]} for e in examples],
            outputs=[{"expected_contains": e["expected_contains"]} for e in examples],
            dataset_id=dataset.id,
        )
        print(f"Created dataset '{DATASET_NAME}' in LangSmith ({len(examples)} examples)")

    evaluate(
        predict,
        data=DATASET_NAME,
        evaluators=[keyword_coverage_evaluator],
        experiment_prefix="sensor-rag-v1",
        client=ls_client,
    )
    print("Eval complete — view results at smith.langchain.com")


if __name__ == "__main__":
    main()
