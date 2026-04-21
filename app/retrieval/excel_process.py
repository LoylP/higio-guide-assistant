from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

from core.config import (
    ASSETS_DIR,
    EXCEL_FILE,
    SHEET_ASSETS,
    SHEET_SERVICES,
)

PLACEHOLDER_PATTERN = re.compile(r"\{([A-Za-z0-9_\-]+)\}")


REQUIRED_SERVICE_COLUMNS = {
    "service_id",
    "category",
    "subcategory",
    "service_name",
    "summary",
    "guideline",
    "tags",
    "status",
}

REQUIRED_ASSET_COLUMNS = {
    "asset_id",
    "service_id",
    "relative_path",
}


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [str(col).strip().lower() for col in df.columns]
    return df


def _read_excel_sheet(sheet_name: str) -> pd.DataFrame:
    """
    Try reading the workbook as xlsx first, then fall back to xlrd
    because some files are legacy .xls but renamed to .xlsx.
    """
    if not EXCEL_FILE.exists():
        raise FileNotFoundError(f"Excel file not found: {EXCEL_FILE}")

    errors = []

    for engine in (None, "openpyxl", "xlrd"):
        try:
            kwargs = {"sheet_name": sheet_name}
            if engine is not None:
                kwargs["engine"] = engine
            return pd.read_excel(EXCEL_FILE, **kwargs)
        except Exception as exc:
            errors.append(f"{engine or 'default'}: {exc}")

    raise RuntimeError(
        f"Failed to read sheet '{sheet_name}' from {EXCEL_FILE}. Errors: {' | '.join(errors)}"
    )


def load_services_df(active_only: bool = True) -> pd.DataFrame:
    df = _normalize_columns(_read_excel_sheet(SHEET_SERVICES))
    missing = REQUIRED_SERVICE_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns in '{SHEET_SERVICES}': {sorted(missing)}")

    df = df.fillna("")
    if active_only:
        df = df[df["status"].astype(str).str.strip().str.lower().isin(["active", ""])].copy()
    df.reset_index(drop=True, inplace=True)
    return df


def load_assets_df() -> pd.DataFrame:
    df = _normalize_columns(_read_excel_sheet(SHEET_ASSETS))
    missing = REQUIRED_ASSET_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns in '{SHEET_ASSETS}': {sorted(missing)}")

    df = df.fillna("")
    if "sort_order" in df.columns:
        df["sort_order"] = pd.to_numeric(df["sort_order"], errors="coerce").fillna(999999)
    else:
        df["sort_order"] = 999999
    df.reset_index(drop=True, inplace=True)
    return df


def extract_placeholders(text: str) -> List[str]:
    if not text:
        return []
    return PLACEHOLDER_PATTERN.findall(text)


def get_asset_map(assets_df: pd.DataFrame) -> Dict[str, dict]:
    asset_map: Dict[str, dict] = {}
    for _, row in assets_df.iterrows():
        asset_id = str(row["asset_id"]).strip()
        if not asset_id:
            continue
        asset_map[asset_id] = row.to_dict()
    return asset_map


def resolve_asset_path(relative_path: str) -> Path:
    return ASSETS_DIR / str(relative_path).strip()


def replace_asset_placeholders(
    guideline: str,
    assets_df: pd.DataFrame,
    include_marker: bool = False,
) -> Tuple[str, List[dict]]:
    if not guideline:
        return "", []

    asset_map = get_asset_map(assets_df)
    placeholders = extract_placeholders(guideline)
    image_items: List[dict] = []
    seen = set()

    rendered = guideline

    for asset_id in placeholders:
        asset_row = asset_map.get(asset_id)
        if not asset_row:
            replacement = f"[Missing image: {asset_id}]" if include_marker else asset_id
            rendered = rendered.replace(f"{{{asset_id}}}", replacement)
            continue

        relative_path = str(asset_row.get("relative_path", "")).strip()
        absolute_path = resolve_asset_path(relative_path)

        image_info = {
            "asset_id": asset_id,
            "service_id": str(asset_row.get("service_id", "")).strip(),
            "relative_path": relative_path,
            "absolute_path": str(absolute_path),
            "exists": absolute_path.exists(),
            "alt_text": str(asset_row.get("alt_text", "")).strip(),
            "sort_order": asset_row.get("sort_order", 999999),
        }

        if asset_id not in seen:
            image_items.append(image_info)
            seen.add(asset_id)

        replacement = f"[Image: {relative_path}]" if include_marker else relative_path
        rendered = rendered.replace(f"{{{asset_id}}}", replacement)

    image_items.sort(key=lambda x: (x["sort_order"], x["asset_id"]))
    rendered = re.sub(r"\n{3,}", "\n\n", rendered).strip()
    return rendered, image_items


def get_service_by_id(services_df: pd.DataFrame, service_id: str) -> dict | None:
    matched = services_df[services_df["service_id"].astype(str) == str(service_id)]
    if matched.empty:
        return None
    return matched.iloc[0].to_dict()