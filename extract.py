"""
Tạo 2 sheet mới vào catalog_filled.xlsx:
  1. asset_map    : trích {IMG_XXX} tags từ guideline → asset_id, service_id
  2. image_assets : quét thư mục ảnh → service_id, relative_path

Cấu trúc thư mục ảnh:
  IMAGES_ROOT/{folder1}/{folder2}/{folder3}/file.png
  → service_id = SVC_{FOLDER1}_{FOLDER2}_{FOLDER3}
  → relative_path = folder1/folder2/folder3/file.png

Chạy:
  python3 build_asset_sheets.py
"""

import re
from pathlib import Path
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment

WORKBOOK_PATH = Path("/mnt/c/Users/Phuc/Downloads/catalog_filled_v2.xlsx")
OUTPUT_PATH   = Path("/mnt/c/Users/Phuc/Downloads/catalog_filled_v2.xlsx")
IMAGES_ROOT   = Path("/mnt/c/Users/Phuc/Downloads/data/images")
SERVICES_SHEET = "services"

IMG_TAG_PATTERN = re.compile(r"\{(IMG_[A-Z0-9_]+)\}")
IMG_EXTENSIONS  = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}

HEADER_FILL  = PatternFill("solid", start_color="4472C4")
HEADER_FONT  = Font(bold=True, color="FFFFFF", name="Arial", size=11)
CELL_FONT    = Font(name="Arial", size=10)
CENTER       = Alignment(horizontal="center", vertical="center")
LEFT         = Alignment(horizontal="left",   vertical="center")


def style_header_row(ws, col_widths: dict):
    for cell in ws[1]:
        cell.font      = HEADER_FONT
        cell.fill      = HEADER_FILL
        cell.alignment = CENTER
    for col_letter, width in col_widths.items():
        ws.column_dimensions[col_letter].width = width
    ws.row_dimensions[1].height = 22


def style_data_rows(ws, alignments: dict):
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.font      = CELL_FONT
            col = cell.column_letter
            cell.alignment = alignments.get(col, LEFT)


# ─────────────────────────────────────────────
# Sheet 1: asset_map
# ─────────────────────────────────────────────

def build_asset_map(wb) -> list[dict]:
    """Quét cột guideline trong sheet services, trích IMG tags."""
    ws = wb[SERVICES_SHEET]
    headers = [c.value for c in ws[1]]

    try:
        idx_svc  = headers.index("service_id") + 1   # 1-based
        idx_guid = headers.index("guideline")  + 1
    except ValueError as e:
        raise ValueError(f"Không tìm thấy cột: {e}")

    rows = []
    for row in ws.iter_rows(min_row=2):
        service_id = row[idx_svc - 1].value or ""
        guideline  = row[idx_guid - 1].value or ""
        tags = IMG_TAG_PATTERN.findall(guideline)
        for tag in tags:
            rows.append({"asset_id": tag, "service_id": service_id})

    return rows


def write_asset_map_sheet(wb, rows: list[dict]):
    sheet_name = "asset_map"
    if sheet_name in wb.sheetnames:
        del wb[sheet_name]
    ws = wb.create_sheet(sheet_name)

    ws.append(["asset_id", "service_id"])
    for r in rows:
        ws.append([r["asset_id"], r["service_id"]])

    style_header_row(ws, {"A": 28, "B": 28})
    style_data_rows(ws, {"A": LEFT, "B": LEFT})
    ws.freeze_panes = "A2"
    print(f"  → asset_map: {len(rows)} rows")


# ─────────────────────────────────────────────
# Sheet 2: image_assets
# ─────────────────────────────────────────────

def slugify_folder(name: str) -> str:
    """Chuẩn hoá tên thư mục thành phần của service_id."""
    name = re.sub(r"[^A-Z0-9]+", "_", name.upper())
    return name.strip("_")


def _sort_key_filename(filename: str) -> tuple:
    """
    Sort key cho tên file ảnh theo thứ tự tự nhiên.
    step1.png  → (0, 1, 0)
    step2.png  → (0, 2, 0)
    step2_2.png→ (0, 2, 2)
    step10.png → (0, 10, 0)
    img_1.png  → (1, 1, 0)
    """
    stem = Path(filename).stem.lower()  # e.g. "step2_2"
    m = re.match(r"^(step|img)[_-]?(\d+)(?:[_-](\d+))?$", stem)
    if m:
        prefix   = 0 if m.group(1) == "step" else 1
        major    = int(m.group(2))
        minor    = int(m.group(3)) if m.group(3) else 0
        return (prefix, major, minor)
    # fallback: sort theo chuỗi với tách số tự nhiên
    parts = re.split(r"(\d+)", stem)
    return (99,) + tuple(int(p) if p.isdigit() else p for p in parts)


def build_image_assets(images_root: Path) -> list[dict]:
    """
    Quét IMAGES_ROOT/{f1}/{f2}/{f3}/*.png
    → service_id = SVC_{F1}_{F2}_{F3}
    → relative_path = f1/f2/f3/file.png

    Sắp xếp: theo service_id, rồi step1 < step2 < step10 < step2_2 ...
    """
    if not images_root.exists():
        print(f"  [WARN] IMAGES_ROOT không tồn tại: {images_root}")
        return []

    # Thu thập tất cả ảnh trước
    raw = []
    for img_file in images_root.rglob("*"):
        if img_file.suffix.lower() not in IMG_EXTENSIONS:
            continue
        rel   = img_file.relative_to(images_root)
        parts = rel.parts   # ('COMPUTE', 'VM', '001', 'step1.png')

        if len(parts) < 4:
            print(f"  [SKIP] Không đủ 3 cấp thư mục: {rel}")
            continue

        folder1, folder2, folder3 = parts[0], parts[1], parts[2]
        service_id    = f"SVC_{slugify_folder(folder1)}_{slugify_folder(folder2)}_{slugify_folder(folder3)}"
        relative_path = "/".join(parts)
        filename      = parts[-1]

        raw.append({
            "service_id":    service_id,
            "relative_path": relative_path,
            "_sort_svc":     service_id,
            "_sort_file":    _sort_key_filename(filename),
        })

    # Sắp xếp: service_id tăng dần → rồi step1, step2, step2_2, step10 ...
    raw.sort(key=lambda r: (r["_sort_svc"], r["_sort_file"]))

    return [{"service_id": r["service_id"], "relative_path": r["relative_path"]} for r in raw]


def write_image_assets_sheet(wb, rows: list[dict]):
    sheet_name = "image_assets"
    if sheet_name in wb.sheetnames:
        del wb[sheet_name]
    ws = wb.create_sheet(sheet_name)

    ws.append(["service_id", "relative_path"])
    for r in rows:
        ws.append([r["service_id"], r["relative_path"]])

    style_header_row(ws, {"A": 30, "B": 60})
    style_data_rows(ws, {"A": LEFT, "B": LEFT})
    ws.freeze_panes = "A2"
    print(f"  → image_assets: {len(rows)} rows")


# ─────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────

def main():
    print(f"Loading: {WORKBOOK_PATH}")
    wb = load_workbook(WORKBOOK_PATH)

    print("\n[1] Building asset_map ...")
    asset_rows = build_asset_map(wb)
    write_asset_map_sheet(wb, asset_rows)

    print("\n[2] Building image_assets ...")
    img_rows = build_image_assets(IMAGES_ROOT)
    write_image_assets_sheet(wb, img_rows)

    wb.save(OUTPUT_PATH)
    print(f"\nDone. Saved: {OUTPUT_PATH}")
    print(f"  asset_map    : {len(asset_rows)} rows")
    print(f"  image_assets : {len(img_rows)} rows")


if __name__ == "__main__":
    main()
