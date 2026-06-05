"""
RAGAS evaluation harness for the full multi-agent bot pipeline.

Supports all four intent types with appropriate metrics per type:

  faq     → RAGAgent.answer_with_context()
            Metrics: Faithfulness + ContextPrecision + AnswerCorrectness
            (Faithfulness is reference-free; the other two need ground_truth)

  weather → ToolAgent.handle_weather()
            Metric: AnswerCorrectness only  (no retrieved contexts)
            Note: falls back to mock weather data when OPENWEATHER_API_KEY is unset.

  todo    → ToolAgent.handle_todo()
            Metric: AnswerCorrectness only  (no retrieved contexts)
            Note: each MCP call is stateless; create/list samples work reliably.
                  update/delete samples require pre-existing task IDs.

  general → GeneralAgent.answer()
            Metric: AnswerCorrectness only  (no retrieved contexts)

Pre-requisites:
  1. pip install -r requirements.txt
  2. FAQ data must be loaded into ChromaDB (POST /upload-faq) before running FAQ samples.
  3. APIM credentials must be set in .env (APIM_SUBSCRIPTION_KEY, APIM_BASE_URL, etc.)

Run:
  python tests/eval/run_eval.py
"""

from __future__ import annotations

import asyncio
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import httpx
from langchain_openai import ChatOpenAI
from ragas import EvaluationDataset, SingleTurnSample, evaluate
from ragas.llms import LangchainLLMWrapper
from ragas.metrics import AnswerCorrectness, ContextPrecision, Faithfulness

from app.agents.general_agent import GeneralAgent
from app.agents.rag_agent import RAGAgent
from app.agents.tool_agent import ToolAgent
from app.config.llm_config import LLMConfig, LLMModelType
from app.config.settings import get_settings
from app.services.chroma_service import ChromaService
from app.services.embedding_service import EmbeddingService
from app.services.weather_service import WeatherService

EVAL_DATASET_PATH = Path(__file__).parent / "eval_dataset.json"
RESULTS_PATH = Path(__file__).parent / "results.json"

SUPPORTED_TYPES = {"faq", "weather", "todo", "general"}


@dataclass
class EvalSample:
    sample_type: str
    question: str
    ground_truth: str
    answer: str = ""
    contexts: list[str] = field(default_factory=list)


def build_judge_llm(settings) -> LangchainLLMWrapper:
    """
    Construct the RAGAS judge LLM using the same APIM credentials and endpoint
    configuration as the rest of the application.
    """
    model_config = LLMConfig.get_model_config(LLMModelType.MINI)

    apim_http_client = httpx.Client(
        headers={"Ocp-Apim-Subscription-Key": settings.apim_subscription_key},
        params={
            "api-version": settings.azure_openai_api_version,
            "deployment-name": model_config["model_name"],
        },
    )

    judge_chat = ChatOpenAI(
        model=model_config["model_name"],
        base_url=settings.apim_base_url,
        api_key=settings.apim_subscription_key,
        http_client=apim_http_client,
    )
    return LangchainLLMWrapper(judge_chat)


async def run_sample(
    sample: EvalSample,
    rag_agent: RAGAgent,
    tool_agent: ToolAgent,
    general_agent: GeneralAgent,
) -> None:
    """Dispatch to the correct agent and populate sample.answer and sample.contexts."""
    t = sample.sample_type

    if t == "faq":
        answer, contexts = await rag_agent.answer_with_context(sample.question)
        sample.answer = answer
        sample.contexts = contexts

    elif t == "weather":
        sample.answer = await tool_agent.handle_weather(sample.question)

    elif t == "todo":
        sample.answer = await tool_agent.handle_todo(sample.question)

    elif t == "general":
        sample.answer = await general_agent.answer(sample.question, history=[])


async def collect_samples(
    eval_data: list[dict],
    rag_agent: RAGAgent,
    tool_agent: ToolAgent,
    general_agent: GeneralAgent,
) -> list[EvalSample]:
    samples: list[EvalSample] = []

    for i, item in enumerate(eval_data, start=1):
        sample_type = item.get("type", "faq")
        question = item["question"]
        ground_truth = item["ground_truth"]

        if sample_type not in SUPPORTED_TYPES:
            print(f"  [{i}] Skipping unknown type '{sample_type}': {question[:60]}")
            continue

        print(f"  [{i}/{len(eval_data)}] [{sample_type.upper()}] {question[:70]}...")

        sample = EvalSample(
            sample_type=sample_type,
            question=question,
            ground_truth=ground_truth,
        )
        try:
            await run_sample(sample, rag_agent, tool_agent, general_agent)
        except Exception as exc:
            print(f"    WARNING: agent call failed — {exc}")
            sample.answer = f"[ERROR: {exc}]"

        samples.append(sample)

    return samples


def evaluate_group(
    group_name: str,
    samples: list[EvalSample],
    metrics: list,
) -> dict:
    """Run ragas.evaluate on a group of samples and return the score dict."""
    ragas_samples = [
        SingleTurnSample(
            user_input=s.question,
            response=s.answer,
            retrieved_contexts=s.contexts,
            reference=s.ground_truth,
        )
        for s in samples
    ]
    dataset = EvaluationDataset(samples=ragas_samples)
    result = evaluate(dataset=dataset, metrics=metrics)
    return result.to_pandas().to_dict(orient="records")


def print_group_results(group_name: str, records: list[dict]) -> None:
    metric_keys = [k for k in records[0] if k not in ("user_input", "response",
                                                        "retrieved_contexts", "reference")]
    print(f"\n{'=' * 60}")
    print(f"  {group_name.upper()} samples ({len(records)})")
    print(f"{'=' * 60}")
    for rec in records:
        print(f"\n  Q: {str(rec.get('user_input', ''))[:65]}...")
        for k in metric_keys:
            val = rec.get(k, float("nan"))
            print(f"     {k:<26} {val:.3f}")

    print(f"\n  Averages:")
    for k in metric_keys:
        vals = [r.get(k, float("nan")) for r in records]
        valid = [v for v in vals if v == v]
        avg = sum(valid) / len(valid) if valid else float("nan")
        print(f"     {k:<26} {avg:.3f}")


def save_results(all_results: dict[str, list[dict]], samples: list[EvalSample]) -> None:
    output = []
    sample_map = {s.question: s for s in samples}

    for group, records in all_results.items():
        for rec in records:
            q = rec.get("user_input", "")
            s = sample_map.get(q)
            output.append({
                "type": group,
                "question": q,
                "answer": rec.get("response", ""),
                "retrieved_contexts": s.contexts if s else [],
                "ground_truth": rec.get("reference", ""),
                **{k: v for k, v in rec.items()
                   if k not in ("user_input", "response", "retrieved_contexts", "reference")},
            })

    RESULTS_PATH.write_text(json.dumps(output, indent=2, ensure_ascii=False))
    print(f"\nDetailed results saved to: {RESULTS_PATH}")


async def main() -> None:
    print("Loading settings...")
    settings = get_settings()

    if not settings.apim_subscription_key or not settings.apim_base_url:
        print(
            "ERROR: APIM_SUBSCRIPTION_KEY and APIM_BASE_URL must be set in .env. "
            "These are required to authenticate the judge LLM through Azure APIM."
        )
        sys.exit(1)

    print("Bootstrapping services...")
    embedding_service = EmbeddingService(settings)
    chroma_service = ChromaService(settings, embedding_service)
    weather_service = WeatherService(settings)

    rag_agent = RAGAgent(settings, chroma_service)
    tool_agent = ToolAgent(settings, weather_service)
    general_agent = GeneralAgent(settings)

    faq_empty = chroma_service.is_faq_collection_empty()
    if faq_empty:
        print(
            "WARNING: The FAQ ChromaDB collection is empty. "
            "FAQ samples will return no-retrieval answers. "
            "Upload an FAQ file via POST /upload-faq for meaningful FAQ scores."
        )

    print(f"\nLoading eval dataset from {EVAL_DATASET_PATH}...")
    eval_data: list[dict] = json.loads(EVAL_DATASET_PATH.read_text(encoding="utf-8"))
    print(f"  {len(eval_data)} samples loaded.")

    print("\nRunning questions through agents...")
    samples = await collect_samples(eval_data, rag_agent, tool_agent, general_agent)

    print("\nBuilding judge LLM (Azure OpenAI via APIM)...")
    evaluator_llm = build_judge_llm(settings)

    faq_metrics = [
        Faithfulness(llm=evaluator_llm),
        ContextPrecision(llm=evaluator_llm),
        AnswerCorrectness(llm=evaluator_llm),
    ]
    non_faq_metrics = [AnswerCorrectness(llm=evaluator_llm)]

    groups: dict[str, list[EvalSample]] = {t: [] for t in SUPPORTED_TYPES}
    for s in samples:
        groups[s.sample_type].append(s)

    all_results: dict[str, list[dict]] = {}

    for group_name, group_samples in groups.items():
        if not group_samples:
            continue
        metrics = faq_metrics if group_name == "faq" else non_faq_metrics
        metric_names = [type(m).__name__ for m in metrics]
        print(f"\nEvaluating {group_name.upper()} ({len(group_samples)} samples) "
              f"with: {', '.join(metric_names)} ...")
        records = evaluate_group(group_name, group_samples, metrics)
        all_results[group_name] = records
        print_group_results(group_name, records)

    save_results(all_results, samples)


if __name__ == "__main__":
    asyncio.run(main())
