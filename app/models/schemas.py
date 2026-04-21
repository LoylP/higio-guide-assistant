"""Data models and schemas for HigioCloud Guide Assistant."""
from dataclasses import dataclass
from typing import Optional


@dataclass
class ServiceRecord:
    service_id: str
    category: str
    subcategory: str
    service_name: str
    summary: str
    guideline: str
    tags: str
    status: str


@dataclass
class AssetRecord:
    asset_id: str
    service_id: str
    relative_path: str
    alt_text: str
    sort_order: int


@dataclass
class SuggestionItem:
    service_id: str
    service_name: str
    confidence: float


@dataclass
class GuideResponse:
    detected_language: str
    matched_service_id: str
    matched_service_name: str
    matched_service_summary: str
    confidence_score: float
    answer_text: str
    rendered_guideline: str
    image_paths: list[str]
    suggestions: list[SuggestionItem]
    is_low_confidence: bool
    error_message: Optional[str] = None