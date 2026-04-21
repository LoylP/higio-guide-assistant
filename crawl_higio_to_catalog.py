import re
import time
from collections import defaultdict, deque
from pathlib import Path
from urllib.parse import urljoin, urlparse, urldefrag

import requests
from bs4 import BeautifulSoup
from openpyxl import load_workbook

BASE_URL = "https://docs.higiocloud.vn/"
WORKBOOK_PATH = Path("data/catalog.xlsx")
OUTPUT_PATH = Path("data/catalog_filled.xlsx")
SHEET_NAME = "services"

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
SLEEP_BETWEEN_REQUESTS = 0.4


def normalize_url(url: str) -> str:
    url, _ = urldefrag(url)
    return url.rstrip("/") or BASE_URL.rstrip("/")


def clean_title(text: str) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    text = re.sub(r"^\d+\.\s*", "", text)
    text = text.replace("chevron-right", "").replace("chevron-left", "")
    return re.sub(r"\s+", " ", text).strip(" -")


def slugify(text: str, max_len: int = 14) -> str:
    text = clean_title(text).upper()
    text = re.sub(r"[^A-Z0-9]+", "_", text).strip("_")
    if not text:
        return "GEN"
    parts = [p for p in text.split("_") if p]
    if len(parts) >= 2 and len("".join(parts[:2])) <= max_len:
        text = "_".join(parts[:2])
    else:
        text = "_".join(parts[:3])
    return text[:max_len].strip("_") or "GEN"


def get_session() -> requests.Session:
    s = requests.Session()
    s.headers.update(HEADERS)
    return s


def get_soup(session: requests.Session, url: str) -> BeautifulSoup:
    resp = session.get(url, timeout=TIMEOUT)
    resp.raise_for_status()
    return BeautifulSoup(resp.text, "lxml")


def same_site(url: str) -> bool:
    return urlparse(url).netloc == urlparse(BASE_URL).netloc


def extract_page_title(soup: BeautifulSoup) -> str:
    for sel in ["main h1", "article h1", "h1", "title"]:
        node = soup.select_one(sel)
        if node:
            text = clean_title(node.get_text(" ", strip=True))
            if text:
                text = re.sub(r"\|\s*HI GIO User Guide.*$", "", text).strip()
                return text
    return ""


def pick_main_node(soup: BeautifulSoup):
    for sel in [
        "main",
        "article",
        "[data-testid='page-content']",
        ".page-content",
        ".theme-doc-markdown",
        "body",
    ]:
        node = soup.select_one(sel)
        if node:
            return node
    return soup


def extract_links(soup: BeautifulSoup, base_url: str, prefix_url: str) -> set[str]:
    links = set()
    main = pick_main_node(soup)
    for a in main.select("a[href]"):
        href = a.get("href", "").strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        abs_url = normalize_url(urljoin(base_url + "/", href))
        if not same_site(abs_url):
            continue
        if abs_url.startswith(prefix_url):
            links.add(abs_url)
    return links


def extract_guideline_text(soup: BeautifulSoup) -> str:
    main = pick_main_node(soup)
    for tag in main.select("script,style,nav,footer,aside,button,svg,img,noscript"):
        tag.decompose()

    blocks = []
    seen = set()
    for node in main.find_all([
        "h1", "h2", "h3", "h4", "p", "li", "pre", "code", "blockquote", "tr"
    ]):
        text = node.get_text(" ", strip=True)
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            continue
        if text in {
            "On this page", "Actions", "Previous", "Next", "Powered by GitBook"
        }:
            continue
        if len(text) < 2:
            continue

        prefix = ""
        if node.name == "li":
            prefix = "- "
        elif node.name in {"h1", "h2", "h3", "h4"}:
            if blocks and blocks[-1] != "":
                blocks.append("")
        value = prefix + text
        if value not in seen:
            blocks.append(value)
            seen.add(value)

    text = "\n".join(blocks)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


def extract_summary(guideline: str, fallback_title: str) -> str:
    if not guideline:
        return fallback_title

    lines = [ln.strip() for ln in guideline.splitlines() if ln.strip()]
    if not lines:
        return fallback_title

    headings = {"overview", "procedure", "introduction", "guideline", "attention", "notes"}
    for i, line in enumerate(lines):
        if line.lower() == "overview" and i + 1 < len(lines):
            return lines[i + 1][:200]
    for line in lines[1:6]:
        if line.lower() not in headings and not line.lower().startswith("step "):
            return line[:200]
    return lines[0][:200]


def build_tags(category: str, subcategory: str, service_name: str) -> str:
    tokens = []
    for part in [category, subcategory, service_name]:
        for t in re.split(r"[^A-Za-z0-9]+", part):
            t = t.strip().lower()
            if len(t) >= 2 and t not in tokens:
                tokens.append(t)
    return ", ".join(tokens[:10])


def bfs_collect_urls(session: requests.Session, category_url: str) -> dict[str, dict]:
    prefix = normalize_url(category_url)
    queue = deque([prefix])
    seen = set()
    pages = {}

    while queue:
        url = queue.popleft()
        if url in seen:
            continue
        seen.add(url)
        try:
            soup = get_soup(session, url)
            time.sleep(SLEEP_BETWEEN_REQUESTS)
        except Exception as e:
            print(f"[WARN] Failed: {url} -> {e}")
            continue

        title = extract_page_title(soup)
        guideline = extract_guideline_text(soup)
        links = extract_links(soup, url, prefix)

        pages[url] = {
            "title": title,
            "guideline": guideline,
            "links": links,
        }

        for nxt in sorted(links):
            if nxt not in seen:
                queue.append(nxt)

    return pages


def url_depth_from_category(category_url: str, page_url: str) -> int:
    base_parts = [p for p in urlparse(normalize_url(category_url)).path.split("/") if p]
    page_parts = [p for p in urlparse(normalize_url(page_url)).path.split("/") if p]
    return max(0, len(page_parts) - len(base_parts))


def organize_rows_for_category(category: str, category_url: str, pages: dict[str, dict]) -> list[dict]:
    category_url = normalize_url(category_url)
    children_by_parent = defaultdict(list)
    for url in pages:
        if url == category_url:
            continue
        parent_path = normalize_url(url.rsplit("/", 1)[0]) if "/" in urlparse(url).path.strip("/") else category_url
        children_by_parent[parent_path].append(url)

    rows = []
    counter = 1

    depth1_urls = [u for u in pages if url_depth_from_category(category_url, u) == 1]
    depth1_urls.sort()

    for sub_url in depth1_urls:
        sub_title = clean_title(pages[sub_url]["title"] or sub_url.rsplit("/", 1)[-1].replace("-", " "))
        child_urls = [u for u in pages if normalize_url(u).startswith(sub_url + "/") and url_depth_from_category(category_url, u) >= 2]
        child_urls = sorted(set(child_urls))

        if child_urls:
            for svc_url in child_urls:
                service_name = clean_title(pages[svc_url]["title"] or svc_url.rsplit("/", 1)[-1].replace("-", " "))
                guideline = pages[svc_url]["guideline"]
                rows.append({
                    "service_id": f"SVC_{slugify(category)}_{slugify(sub_title)}_{counter:03d}",
                    "category": category,
                    "subcategory": sub_title,
                    "service_name": service_name,
                    "summary": extract_summary(guideline, service_name),
                    "guideline": guideline,
                    "tags": build_tags(category, sub_title, service_name),
                    "status": "active",
                })
                counter += 1
        else:
            guideline = pages[sub_url]["guideline"]
            rows.append({
                "service_id": f"SVC_{slugify(category)}_{slugify(sub_title)}_{counter:03d}",
                "category": category,
                "subcategory": sub_title,
                "service_name": sub_title,
                "summary": extract_summary(guideline, sub_title),
                "guideline": guideline,
                "tags": build_tags(category, sub_title, sub_title),
                "status": "active",
            })
            counter += 1

    if not depth1_urls and category_url in pages:
        title = clean_title(pages[category_url]["title"] or category)
        guideline = pages[category_url]["guideline"]
        rows.append({
            "service_id": f"SVC_{slugify(category)}_{slugify(title)}_{counter:03d}",
            "category": category,
            "subcategory": title,
            "service_name": title,
            "summary": extract_summary(guideline, title),
            "guideline": guideline,
            "tags": build_tags(category, title, title),
            "status": "active",
        })

    return rows


def overwrite_services_sheet(rows: list[dict], workbook_path: Path, output_path: Path):
    wb = load_workbook(workbook_path)
    if SHEET_NAME not in wb.sheetnames:
        raise ValueError(f"Workbook does not contain sheet '{SHEET_NAME}'")

    ws = wb[SHEET_NAME]
    headers = [cell.value for cell in ws[1]]
    expected = [
        "service_id", "category", "subcategory", "service_name",
        "summary", "guideline", "tags", "status"
    ]
    if headers[:8] != expected:
        raise ValueError(f"Unexpected columns in {SHEET_NAME}: {headers}")

    if ws.max_row > 1:
        ws.delete_rows(2, ws.max_row - 1)

    for row in rows:
        ws.append([
            row["service_id"],
            row["category"],
            row["subcategory"],
            row["service_name"],
            row["summary"],
            row["guideline"],
            row["tags"],
            row["status"],
        ])

    for col in ["A", "B", "C", "D", "E", "G", "H"]:
        ws.column_dimensions[col].width = max(ws.column_dimensions[col].width or 0, 18)
    ws.column_dimensions["F"].width = 120

    wb.save(output_path)
    print(f"Saved: {output_path}")


def main():
    session = get_session()
    all_rows = []

    for category, category_url in CATEGORY_URLS.items():
        print(f"[INFO] Crawling {category}: {category_url}")
        pages = bfs_collect_urls(session, category_url)
        rows = organize_rows_for_category(category, category_url, pages)
        print(f"[INFO] {category}: {len(rows)} rows")
        all_rows.extend(rows)

    overwrite_services_sheet(all_rows, WORKBOOK_PATH, OUTPUT_PATH)
    print(f"Done. Total rows: {len(all_rows)}")


if __name__ == "__main__":
    main()
