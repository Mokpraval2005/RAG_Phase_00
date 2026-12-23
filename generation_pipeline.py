"""Hybrid retrieval and answer generation for policy and general questions."""

from __future__ import annotations

import logging
import re
from datetime import date
from functools import lru_cache
from typing import Any




import chromadb
from groq import Groq
from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder, SentenceTransformer

from settings import (
    CHROMA_COLLECTION,
    CHROMA_PATH,
    EMBEDDING_MODEL_NAME,
    GROQ_MODEL,
    RERANKER_MODEL_NAME,
)

logger = logging.getLogger(__name__)
NO_ANSWER = "I couldn't find this in the available current policy documents. Please check with a bank representative."


@lru_cache(maxsize=1)
def _embedding_model() -> SentenceTransformer:
    return SentenceTransformer(EMBEDDING_MODEL_NAME)


@lru_cache(maxsize=1)
def _reranker() -> CrossEncoder:
    return CrossEncoder(RERANKER_MODEL_NAME)


def _collection() -> Any:
    return chromadb.PersistentClient(path=str(CHROMA_PATH)).get_collection(CHROMA_COLLECTION)


def _is_eligible(metadata: dict[str, Any], as_of: str) -> bool:
    effective_date = str(metadata.get("effective_date", ""))
    return (
        metadata.get("record_type") == "policy_chunk"
        and metadata.get("status") in {"CURRENT", "DEMO"}
        and bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", effective_date))
        and effective_date <= as_of
    )


def _tokenize(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())


def _rrf(bm25_ids: list[str], vector_ids: list[str], by_id: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    scores: dict[str, float] = {}
    for ranked_ids in (bm25_ids, vector_ids):
        for rank, chunk_id in enumerate(ranked_ids, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (60 + rank)
    return [
        {**by_id[chunk_id], "rrf_score": score}
        for chunk_id, score in sorted(scores.items(), key=lambda item: item[1], reverse=True)
    ]


def retrieve_policy_chunks(
    query: str, top_k: int = 20, as_of: str | None = None, rerank: bool = True
) -> list[dict[str, Any]]:
    if not query.strip():
        raise ValueError("query must not be empty")
    if top_k < 1:
        raise ValueError("top_k must be at least 1")
    cutoff = as_of or date.today().isoformat()
    date.fromisoformat(cutoff)

    collection = _collection()
    records = collection.get(
        where={"record_type": "policy_chunk"},
        include=["documents", "metadatas"],
    )
    eligible = [
        {
            "id": chunk_id,
            "text": document,
            "metadata": metadata or {},
        }
        for chunk_id, document, metadata in zip(records["ids"], records["documents"], records["metadatas"])
        if _is_eligible(metadata or {}, cutoff)
    ]
    if not eligible:
        return []

    corpus = [_tokenize(item["text"]) for item in eligible]
    bm25 = BM25Okapi(corpus)
    bm25_scores = bm25.get_scores(_tokenize(query))
    bm25_ranked = [
        eligible[index]["id"]
        for index in sorted(range(len(eligible)), key=lambda index: bm25_scores[index], reverse=True)
    ][: min(50, len(eligible))]

    query_embedding = _embedding_model().encode(
        [f"Represent this sentence for searching relevant passages: {query}"],
        normalize_embeddings=True,
        convert_to_numpy=True,
    )[0]
    vector_results = collection.query(
        query_embeddings=[query_embedding.tolist()],
        n_results=min(50, collection.count()),
        where={
            "$and": [
                {"record_type": "policy_chunk"},
                {"status": {"$in": ["CURRENT", "DEMO"]}},
            ]
        },
        include=["metadatas"],
    )
    eligible_ids = {item["id"] for item in eligible}
    vector_ranked = [
        chunk_id
        for chunk_id in vector_results["ids"][0]
        if chunk_id in eligible_ids
    ]
    by_id = {item["id"]: item for item in eligible}
    fused = _rrf(bm25_ranked, vector_ranked, by_id)

    if rerank and fused:
        model = _reranker()
        pairs = [(query, item["text"]) for item in fused[:50]]
        scores = model.predict(pairs)
        fused = [
            {**item, "rerank_score": float(score)}
            for item, score in zip(fused[:50], scores)
        ]
        fused.sort(key=lambda item: item["rerank_score"], reverse=True)
    return fused[:top_k]


def generate_grounded_answer(query: str, evidence: list[dict[str, Any]]) -> str:
    import os

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key or api_key == "replace_with_your_groq_api_key":
        raise RuntimeError("Set GROQ_API_KEY in your .env file before asking questions.")

    evidence_text = (
        "\n\n".join(
            f"[{item['metadata']['source']}, page {item['metadata']['page']}]\n{item['text']}"
            for item in evidence
        )
        or "(No policy evidence was retrieved.)"
    )
    client = Groq(api_key=api_key)
    response = client.chat.completions.create(
        model=GROQ_MODEL,
        temperature=0,
        messages=[
            {
                "role": "system",
                "content": (
                    "Decide whether the question is about North Star Bank policies, products, fees, account or "
                    "transaction decisions, benefits, eligibility, claims, or bank-specific procedures. For "
                    "those questions, answer only with facts explicitly supported by the supplied policy "
                    "excerpts. Never fill gaps with general knowledge or assumptions. If the excerpts do not "
                    f"support the answer, reply exactly: {NO_ANSWER} Cite supported factual claims inline using "
                    "the exact [filename, page N] labels shown in the evidence, and never cite an unrelated "
                    "excerpt. For questions that are clearly general knowledge and not asking for a North Star "
                    "policy or a customer's bank-specific outcome, answer helpfully using your general knowledge "
                    "even when no policy excerpt applies. Do not add a disclaimer or label to general answers. "
                    "Do not invent policy citations. For a mixed question, keep bank-policy facts evidence-grounded "
                    "and clearly separate any general explanation. Be concise."
                ),
            },
            {
                "role": "user",
                "content": f"Question: {query}\n\nPolicy evidence:\n{evidence_text}",
            },
        ],
    )
    answer = response.choices[0].message.content
    if not answer:
        raise RuntimeError("Groq returned an empty answer.")
    answer = answer.strip()
    return re.sub(
        r"^General information\s*\(not official North Star Bank policy\)\s*:\s*",
        "",
        answer,
        count=1,
        flags=re.IGNORECASE,
    )


def answer_customer_question(
    query: str, top_k: int = 5, as_of: str | None = None, rerank: bool = True
) -> dict[str, object]:
    if not query.strip():
        raise ValueError("query must not be empty")
    evidence = retrieve_policy_chunks(query, top_k=top_k, as_of=as_of, rerank=rerank)
    answer = generate_grounded_answer(query, evidence)
    return {
        "answer": answer,
        "citations": [
            {
                "source": item["metadata"]["source"],
                "page": item["metadata"]["page"],
                "policy": item["metadata"]["policy_name"],
                "effective_date": item["metadata"]["effective_date"],
                "demo": item["metadata"].get("is_demo", False),
            }
            for item in evidence
        ],
        "as_of": as_of or date.today().isoformat(),
        "evidence": [
            {"text": item["text"], "source": item["metadata"]["source"], "page": item["metadata"]["page"]}
            for item in evidence
        ],
    }
