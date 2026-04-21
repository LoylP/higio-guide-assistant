"""Data models and schemas for HigioCloud Guide Assistant."""
from dataclasses import dataclass
from typing import Optional


@dataclass
class ServiceRecord:
    """Represents a service record from the services sheet."""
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
    """Represents an asset record from the assets sheet."""
    asset_id: str
    service_id: str
    relative_path: str
    alt_text: str
    sort_order: int


@dataclass
class SuggestionItem:
    """Represents a suggestion when confidence is low."""
    service_id: str
    service_name: str
    confidence: float


@dataclass
class GuideResponse:
    """The final response from the assistant service."""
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
