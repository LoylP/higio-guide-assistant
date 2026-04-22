"""
Chỉ tải ảnh từ docs.higiocloud.vn dùng Playwright.
Lưu theo cấu trúc: images/{category}/{subcategory}/{service_name}/stepN.png

Cài đặt:
    pip install playwright beautifulsoup4 lxml requests
    playwright install chromium
"""

import re
import time
import asyncio
from collections import defaultdict, deque
from pathlib import Path
from urllib.parse import urljoin, urlparse, urldefrag

import requests
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright, Page

BASE_URL = "https://docs.higiocloud.vn/"
IMAGES_ROOT = Path("/mnt/c/Users/Phuc/Downloads/data2/images")

CATEGORY_URLS = {
    "COMPUTE": urljoin(BASE_URL, "compute"),
    "STORAGE": urljoin(BASE_URL, "hi-gio-s3-storage"),
    "BACK-UP AS A SERVICE": urljoin(BASE_URL, "back-up-as-a-service"),
    "DISASTER AS A SERVICE": urljoin(BASE_URL, "hi-gio-draas"),
    "NETWORK": urljoin(BASE_URL, "network"),
    "MANAGEMENT": urljoin(BASE_URL, "management"),
    "CONTAINER": urljoin(BASE_URL, "hi-gio-kubernetes"),
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}

TIMEOUT = 30
SLEEP_BETWEEN_PAGES = 0.8
VALID_IMG_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
SKIP_PATTERNS = re.compile(
    r"(logo|favicon|icon|avatar|badge|spinner|loading|placeholder|brand)",
    re.IGNORECASE,
)
STEP_PATTERN = re.compile(r"(?:^|\b)step\s*(\d+)", re.IGNORECASE)


# ─────────────────────────────────────────────
# URL helpers
# ─────────────────────────────────────────────

def normalize_url(url: str) -> str:
    url, _ = urldefrag(url)
    return url.rstrip("/") or BASE_URL.rstrip("/")

def same_site(url: str) -> bool:
    return urlparse(url).netloc == urlparse(BASE_URL).netloc

def url_depth_from_category(category_url: str, page_url: str) -> int:
    base_parts = [p for p in urlparse(normalize_url(category_url)).path.split("/") if p]
    page_parts = [p for p in urlparse(normalize_url(page_url)).path.split("/") if p]
    return max(0, len(page_parts) - len(base_parts))


# ─────────────────────────────────────────────
# Text helpers
# ─────────────────────────────────────────────

def clean_title(text: str) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    text = re.sub(r"^\d+\.\s*", "", text)
    text = text.replace("chevron-right", "").replace("chevron-left", "")
    return re.sub(r"\s+", " ", text).strip(" -")

def safe_dirname(text: str, max_len: int = 60) -> str:
    text = re.sub(r"[^\w\s\-]", "", text or "untitled", flags=re.UNICODE).strip()
    text = re.sub(r"[\s/\\]+", "_", text)
    return text[:max_len].strip("_") or "untitled"


# ─────────────────────────────────────────────
# DOM helpers
# ─────────────────────────────────────────────

def pick_main_node(soup: BeautifulSoup):
    for sel in ["main", "article", "[data-testid='page-content']",
                ".page-content", ".theme-doc-markdown", "body"]:
        node = soup.select_one(sel)
        if node:
            return node
    return soup

def extract_page_title(soup: BeautifulSoup) -> str:
    for sel in ["main h1", "article h1", "h1", "title"]:
        node = soup.select_one(sel)
        if node:
            text = clean_title(node.get_text(" ", strip=True))
            if text:
                return re.sub(r"\|\s*HI GIO User Guide.*$", "", text).strip()
    return ""

def extract_links(soup: BeautifulSoup, base_url: str, prefix_url: str) -> set[str]:
    links = set()
    main = pick_main_node(soup)
    for a in main.select("a[href]"):
        href = a.get("href", "").strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        abs_url = normalize_url(urljoin(base_url + "/", href))
        if same_site(abs_url) and abs_url.startswith(prefix_url):
            links.add(abs_url)
    return links


# ─────────────────────────────────────────────
# Image helpers
# ─────────────────────────────────────────────

def _detect_step_number(img_tag) -> int | None:
    """
    Tìm Step N gần nhất PHÍA TRƯỚC <img> trong luồng document.
    Duyệt find_all_previous() — lấy element đầu tiên (gần nhất) có chứa
    'Step N' với text ngắn (tránh bắt nhầm container bọc toàn trang).
    """
    BEARER = {"p", "li", "h1", "h2", "h3", "h4", "h5", "h6",
              "strong", "b", "span", "td", "div"}
    for prev in img_tag.find_all_previous(BEARER):
        text = prev.get_text(" ", strip=True)
        # Bỏ qua node text quá dài — đó là container bọc nhiều step
        if len(text) > 400:
            continue
        m = STEP_PATTERN.search(text)
        if m:
            return int(m.group(1))
    return None

def _get_img_extension(url: str, content_type: str = "") -> str:
    path_ext = Path(urlparse(url).path).suffix.lower()
    if path_ext in VALID_IMG_EXTENSIONS:
        return path_ext
    ct_map = {
        "image/png": ".png", "image/jpeg": ".jpg",
        "image/gif": ".gif", "image/webp": ".webp", "image/svg+xml": ".svg",
    }
    for ct_key, ext in ct_map.items():
        if ct_key in content_type:
            return ext
    return ".png"

def download_images_for_page(
    session: requests.Session,
    soup: BeautifulSoup,
    page_url: str,
    save_dir: Path,
) -> int:
    """Tải ảnh, trả về số ảnh đã tải.
    
    Đặt tên:
      - Ảnh đầu tiên dưới Step N  → stepN.png
      - Ảnh thứ 2 dưới Step N     → stepN_2.png
      - Ảnh thứ 3 dưới Step N     → stepN_3.png
      - Ảnh không thuộc step nào  → img_1.png, img_2.png ...
    """
    main = pick_main_node(soup)
    img_tags = main.find_all("img")
    if not img_tags:
        print("    (no images)")
        return 0

    save_dir.mkdir(parents=True, exist_ok=True)

    # Đếm riêng từng step: {step_num: count}
    step_counter: dict[int | None, int] = defaultdict(int)
    downloaded = 0

    for img in img_tags:
        src = (
            img.get("src") or img.get("data-src") or
            img.get("data-lazy-src") or img.get("data-original") or ""
        ).strip()

        if not src or src.startswith("data:") or SKIP_PATTERNS.search(src):
            continue

        abs_src  = urljoin(page_url, src)
        step_num = _detect_step_number(img)

        # Tăng counter CHO ĐÚNG step này
        step_counter[step_num] += 1
        count = step_counter[step_num]

        if step_num is not None:
            # count=1 → stepN.png, count=2 → stepN_2.png, ...
            base_name = f"step{step_num}" if count == 1 else f"step{step_num}_{count}"
        else:
            base_name = f"img_{count}"

        try:
            resp = session.get(abs_src, headers=HEADERS, timeout=TIMEOUT, stream=True)
            resp.raise_for_status()
            ext      = _get_img_extension(abs_src, resp.headers.get("Content-Type", ""))
            filepath = save_dir / (base_name + ext)
            with open(filepath, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    f.write(chunk)
            step_label = f"step{step_num}" if step_num is not None else "no-step"
            print(f"    ✓ {base_name + ext}  [{step_label}]")
            downloaded += 1
            time.sleep(0.1)
        except Exception as e:
            print(f"    ✗ {abs_src[:80]}: {e}")

    if downloaded == 0:
        print("    (no downloadable images)")
    return downloaded


# ─────────────────────────────────────────────
# Playwright render
# ─────────────────────────────────────────────

async def get_rendered_html(page: Page, url: str) -> str:
    try:
        await page.goto(url, wait_until="networkidle", timeout=60_000)
        await page.wait_for_timeout(1500)
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await page.wait_for_timeout(1000)
        await page.evaluate("window.scrollTo(0, 0)")
        await page.wait_for_timeout(500)
        return await page.content()
    except Exception as e:
        print(f"  [WARN] Playwright failed: {url}: {e}")
        return ""


# ─────────────────────────────────────────────
# BFS + tải ảnh
# ─────────────────────────────────────────────

async def crawl_and_download_category(
    session: requests.Session,
    category: str,
    category_url: str,
):
    prefix = normalize_url(category_url)
    queue = deque([prefix])
    seen = set()
    # {url: {"soup", "title", "sub_title"}}
    pages: dict[str, dict] = {}

    print(f"\n{'='*60}")
    print(f"[CRAWL] {category}: {category_url}")
    print(f"{'='*60}")

    # ── Phase 1: BFS fetch tất cả trang bằng Playwright ──
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent=HEADERS["User-Agent"],
            java_script_enabled=True,
        )
        page = await context.new_page()

        while queue:
            url = queue.popleft()
            if url in seen:
                continue
            seen.add(url)
            print(f"  [FETCH] {url}")

            html = await get_rendered_html(page, url)
            if not html:
                continue
            await asyncio.sleep(SLEEP_BETWEEN_PAGES)

            soup = BeautifulSoup(html, "lxml")
            title = extract_page_title(soup)
            links = extract_links(soup, url, prefix)

            pages[url] = {"soup": soup, "title": title, "page_url": url}

            for nxt in sorted(links):
                if nxt not in seen:
                    queue.append(nxt)

        await browser.close()

    print(f"  → Fetched {len(pages)} pages")

    # ── Phase 2: Tải ảnh theo cấu trúc category/sub/service ──
    depth1_urls = sorted(u for u in pages if url_depth_from_category(category_url, u) == 1)
    total_imgs = 0

    for sub_url in depth1_urls:
        sub_title = clean_title(
            pages[sub_url]["title"] or sub_url.rsplit("/", 1)[-1].replace("-", " ")
        )
        child_urls = sorted(set(
            u for u in pages
            if normalize_url(u).startswith(sub_url + "/")
            and url_depth_from_category(category_url, u) >= 2
        ))
        targets = child_urls if child_urls else [sub_url]

        for svc_url in targets:
            service_name = clean_title(
                pages[svc_url]["title"] or svc_url.rsplit("/", 1)[-1].replace("-", " ")
            )
            img_dir = (
                IMAGES_ROOT
                / safe_dirname(category)
                / safe_dirname(sub_title)
                / safe_dirname(service_name)
            )
            print(f"\n[IMG] {category} > {sub_title} > {service_name}")
            n = download_images_for_page(session, pages[svc_url]["soup"], pages[svc_url]["page_url"], img_dir)
            total_imgs += n

    # fallback nếu không có depth-1
    if not depth1_urls and prefix in pages:
        title = clean_title(pages[prefix]["title"] or category)
        img_dir = IMAGES_ROOT / safe_dirname(category) / safe_dirname(title)
        print(f"\n[IMG] {category} > {title}")
        n = download_images_for_page(session, pages[prefix]["soup"], pages[prefix]["page_url"], img_dir)
        total_imgs += n

    print(f"\n  → {category}: {total_imgs} images downloaded")
    return total_imgs


# ─────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────

async def main_async():
    session = requests.Session()
    session.headers.update(HEADERS)
    grand_total = 0

    for category, category_url in CATEGORY_URLS.items():
        n = await crawl_and_download_category(session, category, category_url)
        grand_total += n

    print(f"\n{'='*60}")
    print(f"Done. Total images downloaded: {grand_total}")
    print(f"Saved under: {IMAGES_ROOT.resolve()}")

def main():
    asyncio.run(main_async())

if __name__ == "__main__":
    main()
