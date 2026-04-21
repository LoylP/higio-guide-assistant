from __future__ import annotations

import re
from typing import List

import pandas as pd
from rank_bm25 import BM25Okapi

from core.config import BM25_TOP_K


def normalize_text(text: str) -> str:
    text = str(text or "").lower().strip()
    text = re.sub(r"[_/\\\-]+", " ", text)
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def tokenize_text(text: str) -> List[str]:
    return [tok for tok in normalize_text(text).split() if tok]


def build_document_text(row: pd.Series) -> str:
    fields = ["service_name", "summary", "tags", "category", "subcategory"]
    parts = []

    for field in fields:
        value = row.get(field, "")
        if pd.isna(value):
            value = ""
        parts.append(str(value))

    return " ".join(parts).strip()


class BM25GuideSearch:
    def __init__(self, services_df: pd.DataFrame):
        self.services_df = services_df.copy()
        self.services_df["search_document"] = self.services_df.apply(build_document_text, axis=1)
        self.corpus_tokens = [
            tokenize_text(doc) for doc in self.services_df["search_document"].tolist()
        ]
        self.bm25 = BM25Okapi(self.corpus_tokens)

    def search(self, query: str, top_k: int = BM25_TOP_K) -> List[dict]:
        query_tokens = tokenize_text(query)
        if not query_tokens:
            return []

        bm25_scores = self.bm25.get_scores(query_tokens)
        result_df = self.services_df.copy()
        result_df["bm25_score"] = bm25_scores

        min_score = float(result_df["bm25_score"].min())
        max_score = float(result_df["bm25_score"].max())

        if max_score == min_score:
            result_df["bm25_norm"] = 1.0
        else:
            result_df["bm25_norm"] = (
                (result_df["bm25_score"] - min_score) / (max_score - min_score)
            )

        top_df = result_df.sort_values(
            by=["bm25_norm", "service_name"],
            ascending=[False, True],
        ).head(top_k)

        return top_df.to_dict(orient="records")