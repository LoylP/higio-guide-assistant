"""
Sửa lại các {IMG_XXX_YY} tag trong cột guideline của sheet services.

Logic:
  - Quét từng dòng guideline, tìm tất cả {IMG_...} tags
  - Với mỗi tag, xác định nó nằm dưới Step nào (dựa vào text trước tag)
  - Tính lại 2 số cuối: step_num → "04", ảnh thứ 2 → "04_2", thứ 3 → "04_3"
  - Chỉ thay phần số cuối, giữ nguyên prefix (VD: IMG_AUTOSCALE_001)

Ví dụ:
  {IMG_AUTOSCALE_001_05}  nằm dưới Step 4, là ảnh thứ 2 của step 4
  → sửa thành {IMG_AUTOSCALE_001_04_2}

Chạy:
  python3 fix_img_tags.py
"""

import re
from pathlib import Path
from openpyxl import load_workbook

WORKBOOK_PATH  = Path("/mnt/c/Users/Phuc/Downloads/catalog_filled_v2.xlsx")
OUTPUT_PATH    = Path("/mnt/c/Users/Phuc/Downloads/catalog_filled_v2.xlsx")
SERVICES_SHEET = "services"

# Khớp toàn bộ tag: {IMG_ANYTHING}
IMG_TAG_RE  = re.compile(r"\{(IMG_[A-Z0-9_]+)\}")
# Khớp "Step N" hoặc "Step N:" trong văn bản
STEP_RE     = re.compile(r"\bstep\s*(\d+)", re.IGNORECASE)
# Tách prefix khỏi phần số cuối
# Prefix = phần IMG_XXX_NNN (không kể 2 số cuối)
# VD: IMG_AUTOSCALE_001_05   → prefix=IMG_AUTOSCALE_001, old_suffix=05
# VD: IMG_AUTOSCALE_001_05_2 → prefix=IMG_AUTOSCALE_001, old_suffix=05_2
PREFIX_RE   = re.compile(r"^(IMG(?:_[A-Z0-9]+)+?)_(\d{2}(?:_\d+)?)$")


def detect_step_before(text: str, tag_pos: int) -> int | None:
    """
    Tìm Step N gần nhất TRƯỚC vị trí tag_pos trong chuỗi text.
    Duyệt từng dòng ngược từ vị trí tag trở lên, lấy dòng đầu tiên có 'Step N'.
    """
    substring = text[:tag_pos]
    # Tách thành các dòng, duyệt từ dưới lên
    lines = substring.splitlines()
    for line in reversed(lines):
        m = STEP_RE.search(line)
        if m:
            return int(m.group(1))
    return None


def fix_guideline(guideline: str) -> tuple[str, list[str]]:
    """
    Nhận vào 1 chuỗi guideline, trả về:
      - guideline đã sửa
      - list các thay đổi đã thực hiện (để log)
    
    Thuật toán:
      1. Tìm tất cả {IMG_...} tags theo thứ tự xuất hiện
      2. Với mỗi tag xác định step_num từ text phía trước
      3. Dùng step_counter[step_num] để tính thứ tự ảnh trong step đó
      4. Tính lại suffix đúng: "04" hoặc "04_2", "04_3"...
      5. Thay thế suffix cũ bằng suffix mới (chỉ nếu khác)
    """
    changes = []
    step_counter: dict[int | None, int] = {}

    # Tìm tất cả match theo thứ tự
    matches = list(IMG_TAG_RE.finditer(guideline))
    if not matches:
        return guideline, []

    # Xây replacement map: {old_full_tag: new_full_tag}
    # (dùng list để giữ thứ tự, xử lý từng match một)
    result = guideline

    # Dịch chuyển offset khi replace (vì string thay đổi độ dài)
    offset = 0

    for match in matches:
        original_inner = match.group(1)   # VD: IMG_AUTOSCALE_001_05
        tag_start = match.start() + offset
        tag_end   = match.end()   + offset

        # Tách prefix và old suffix
        m_prefix = PREFIX_RE.match(original_inner)
        if not m_prefix:
            # Tag không đúng format — bỏ qua
            continue

        prefix     = m_prefix.group(1)   # VD: IMG_AUTOSCALE_001
        old_suffix = m_prefix.group(2)   # VD: 05  hoặc 05_2

        # Xác định step_num từ text trước tag (dùng text gốc trước khi replace)
        text_before_tag = result[:tag_start]
        step_num = detect_step_before(text_before_tag, len(text_before_tag))

        # Tăng counter cho step này
        if step_num not in step_counter:
            step_counter[step_num] = 0
        step_counter[step_num] += 1
        count = step_counter[step_num]

        # Tính suffix mới
        if step_num is not None:
            step_str   = f"{step_num:02d}"          # 4 → "04", 12 → "12"
            new_suffix = step_str if count == 1 else f"{step_str}_{count}"
        else:
            # Không tìm được step → giữ nguyên suffix cũ, không sửa
            new_suffix = old_suffix

        new_inner = f"{prefix}_{new_suffix}"

        if new_inner != original_inner:
            old_tag = f"{{{original_inner}}}"
            new_tag = f"{{{new_inner}}}"
            changes.append(f"  {old_tag} → {new_tag}  (step={step_num}, #{count})")

            # Thực hiện replace tại đúng vị trí
            result = result[:tag_start] + new_tag + result[tag_end:]
            offset += len(new_tag) - len(old_tag)

    return result, changes


def main():
    print(f"Loading: {WORKBOOK_PATH}")
    wb = load_workbook(WORKBOOK_PATH)

    if SERVICES_SHEET not in wb.sheetnames:
        raise ValueError(f"Sheet '{SERVICES_SHEET}' không tồn tại")

    ws = wb[SERVICES_SHEET]
    headers = [c.value for c in ws[1]]

    try:
        idx_svc  = headers.index("service_id") + 1
        idx_guid = headers.index("guideline")  + 1
    except ValueError as e:
        raise ValueError(f"Không tìm thấy cột: {e}")

    total_changes = 0
    total_rows_changed = 0

    for row in ws.iter_rows(min_row=2):
        cell_svc  = row[idx_svc  - 1]
        cell_guid = row[idx_guid - 1]

        guideline = cell_guid.value
        if not guideline:
            continue

        new_guideline, changes = fix_guideline(str(guideline))

        if changes:
            service_id = cell_svc.value or "(unknown)"
            print(f"\n[FIX] {service_id}")
            for c in changes:
                print(c)
            cell_guid.value = new_guideline
            total_changes += len(changes)
            total_rows_changed += 1

    wb.save(OUTPUT_PATH)
    print(f"\n{'='*60}")
    print(f"Done. Đã sửa {total_changes} tag trong {total_rows_changed} dòng.")
    print(f"Saved: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
