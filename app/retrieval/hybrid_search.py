from __future__ import annotations

import re
from typing import Dict, List

import pandas as pd
from rapidfuzz import fuzz

from core.config import HYBRID_WEIGHTS, VIETNAMESE_CHARS
from retrieval.bm25_search import BM25GuideSearch, normalize_text


VI_TO_EN_PHRASES = [
    ("máy ảo", "virtual machine"),
    ("vm", "virtual machine"),
    ("mẫu", "template"),
    ("template vm", "vm template"),
    ("từ mẫu", "from template"),
    ("từ template", "from template"),
    ("từ iso", "from iso"),
    ("file iso", "iso"),
    ("ổ đĩa", "storage"),
    ("lưu trữ", "storage"),
    ("mạng", "network"),
    ("bật nguồn", "power on"),
    ("hệ điều hành", "operating system"),
    ("tạo", "create"),
    ("mới", "new"),
]


def detect_language(query: str) -> str:
    if any(ch in VIETNAMESE_CHARS for ch in query):
        return "vi"

    lowered = query.lower()
    vi_keywords = ["cách", "hướng dẫn", "làm sao", "tạo", "máy ảo", "giúp tôi", "cho tôi"]
    if any(k in lowered for k in vi_keywords):
        return "vi"

    return "en"


def rewrite_vi_query_to_en(query: str) -> str:
    text = normalize_text(query)

    for vi, en in VI_TO_EN_PHRASES:
        text = re.sub(rf"\b{re.escape(vi)}\b", en, text)

    # clean again
    text = re.sub(r"\s+", " ", text).strip()

    # domain-friendly normalization
    text = text.replace("virtual machine virtual machine", "virtual machine")
    text = text.replace("from from", "from")
    text = text.replace("create create", "create")

    return text


def build_metadata_text(row: pd.Series) -> str:
    fields = ["summary", "tags", "category", "subcategory"]
    parts = []
    for field in fields:
        value = row.get(field, "")
        if pd.isna(value):
            value = ""
        parts.append(str(value))
    return " ".join(parts).strip()


class HybridGuideSearch:
    def __init__(self, services_df: pd.DataFrame):
        self.services_df = services_df.copy()
        self.bm25_search = BM25GuideSearch(self.services_df)

    def search(self, query: str, top_k: int = 10) -> List[Dict]:
        language = detect_language(query)
        rewritten_query = rewrite_vi_query_to_en(query) if language == "vi" else normalize_text(query)

        bm25_results = self.bm25_search.search(rewritten_query, top_k=len(self.services_df))
        bm25_map = {
            item["service_id"]: float(item.get("bm25_norm", 0.0))
            for item in bm25_results
        }

        result_df = self.services_df.copy()
        result_df["rewritten_query"] = rewritten_query
        result_df["language"] = language
        result_df["bm25_norm"] = result_df["service_id"].map(bm25_map).fillna(0.0)

        result_df["service_name_fuzzy"] = result_df["service_name"].apply(
            lambda x: fuzz.partial_ratio(rewritten_query, normalize_text(x)) / 100.0
        )

        result_df["metadata_text"] = result_df.apply(build_metadata_text, axis=1)
        result_df["metadata_fuzzy"] = result_df["metadata_text"].apply(
            lambda x: fuzz.partial_ratio(rewritten_query, normalize_text(x)) / 100.0
        )

        result_df["final_score"] = (
            HYBRID_WEIGHTS["bm25"] * result_df["bm25_norm"]
            + HYBRID_WEIGHTS["service_name_fuzzy"] * result_df["service_name_fuzzy"]
            + HYBRID_WEIGHTS["metadata_fuzzy"] * result_df["metadata_fuzzy"]
        )

        top_df = result_df.sort_values(
            by=["final_score", "service_name"],
            ascending=[False, True],
        ).head(top_k)

        return top_df.to_dict(orient="records")