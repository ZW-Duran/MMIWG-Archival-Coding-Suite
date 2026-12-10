"""Shared PDF reading, path sanitization, CSV reading, and NewsBank metadata extraction utilities."""

import csv
import os
import re

try:
    import pymupdf as fitz  # PyMuPDF
except ImportError:
    fitz = None


def clean_path(raw_path: str) -> str:
    """Clean quotes, whitespace, tilde, and PowerShell `&` prefixes from pasted file paths."""
    if not raw_path:
        return ""
    p = raw_path.strip()
    if p.startswith("&"):
        p = p[1:].strip()
    while len(p) >= 2 and ((p[0] == '"' and p[-1] == '"') or (p[0] == "'" and p[-1] == "'")):
        p = p[1:-1].strip()
    if not p:
        return ""
    return os.path.normpath(os.path.expanduser(p))


def read_csv_rows_safe(csv_path: str) -> list[list[str]]:
    """Read CSV rows using utf-8-sig -> utf-8 -> gbk -> latin-1 encoding fallback."""
    for enc in ("utf-8-sig", "utf-8", "gbk", "latin-1"):
        try:
            with open(csv_path, mode="r", encoding=enc, newline="") as f:
                return list(csv.reader(f))
        except UnicodeDecodeError:
            continue
    with open(csv_path, mode="r", encoding="utf-8", errors="ignore", newline="") as f:
        return list(csv.reader(f))


def is_probable_header_row(row: list[str]) -> bool:
    """Return True if a CSV row looks like a spreadsheet header row (BOM-safe)."""
    if not row:
        return False
    norm = [str(c).lstrip("\ufeff").strip().lower() for c in row]
    if "author last name" in norm or "newspaper/publisher" in norm:
        return True
    if len(norm) >= 2 and norm[0] in ("article title", "articles title") and "author" in norm[1]:
        return True
    return False


def read_source_file_content(file_path: str) -> str:
    """Read text content from a .txt or .pdf file."""
    if not file_path or not os.path.exists(file_path):
        return ""

    ext = os.path.splitext(file_path)[1].lower()

    if ext == ".txt":
        for enc in ("utf-8-sig", "utf-8", "gbk", "gb2312", "latin-1"):
            try:
                with open(file_path, "r", encoding=enc) as f:
                    return f.read()
            except UnicodeDecodeError:
                continue
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()

    if ext == ".pdf":
        if fitz is None:
            raise RuntimeError("PyMuPDF (pymupdf) is required to read PDF files.")
        text_blocks = []
        with fitz.open(file_path) as doc:
            for page in doc:
                for b in page.get_text("blocks"):
                    if b[4].strip():
                        text_blocks.append(b[4].strip())
        return "\n\n".join(text_blocks)

    return ""


def extract_newsbank_metadata(doc) -> dict:
    """Extract first-line NewsBank article metadata from page 0 using month-anchor regex."""
    data = {
        "Author last": "N/A",
        "Author First": "N/A",
        "Other Authors (if any)": "",
        "Newspaper/Publisher": "",
        "Publication Year": "",
        "Article Title": "",
        "Publication Location": "",
        "Contextual Location": "",
        "News Source": "NewsBank",
        "Date of publication": "",
        "page (if any)": "",
    }
    if not doc or len(doc) == 0:
        return data

    page = doc[0]
    rect = fitz.Rect(0, 0, page.rect.width, 100)
    lines = page.get_textbox(rect).strip().split("\n")

    first_line = ""
    for line in lines:
        if line.strip():
            first_line = line.strip()
            break

    months = (
        r"(?:Jan(?:uary|\.)?|Feb(?:ruary|\.)?|Mar(?:ch|\.)?|Apr(?:il|\.)?|May|"
        r"Jun(?:e|\.)?|Jul(?:y|\.)?|Aug(?:ust|\.)?|Sep(?:tember|t|\.)?|"
        r"Oct(?:ober|\.)?|Nov(?:ember|\.)?|Dec(?:ember|\.)?)"
    )
    pattern = re.compile(
        rf"^(?:(?P<last>[^,]+?),\s*(?P<first>[^:]+?)\s*:\s*)?(?P<title>.+?)\s*-\s*(?P<publisher>.+?)\s*-\s*(?P<date>{months}\b.*?)\s*-\s*(?P<page>.*)$",
        re.IGNORECASE,
    )

    match = pattern.match(first_line)
    if match:
        gd = match.groupdict()
        data["Author last"] = gd.get("last", "N/A").strip() if gd.get("last") else "N/A"
        data["Author First"] = gd.get("first", "N/A").strip() if gd.get("first") else "N/A"
        data["Article Title"] = gd.get("title", "").strip()
        data["Newspaper/Publisher"] = gd.get("publisher", "").strip()
        data["Date of publication"] = gd.get("date", "").strip()
        data["page (if any)"] = gd.get("page", "").strip()
        year_match = re.search(r"\d{4}", data["Date of publication"])
        if year_match:
            data["Publication Year"] = year_match.group(0)
    else:
        data["Article Title"] = first_line

    return data
