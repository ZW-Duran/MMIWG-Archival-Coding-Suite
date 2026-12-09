"""Multi-document PDF article splitting, deterministic NewsBank metadata parsing, and CSV row alignment."""

from __future__ import annotations

import csv
import os
import re
from pathlib import Path
from typing import Any

import pymupdf as fitz  # PyMuPDF

STANDARD_CSV_HEADER = [
    "Article Title",
    "Author Last Name",
    "Author First Name",
    "Other Authors",
    "Newspaper/Publisher",
    "Publication Year",
    "Publication Location (City, County, State) Where was the article published? ",
    "Contextual Location (City, County, State) Where is the article talking about? If mutliple locations are referenced, list them all. If national, write national",
    "News Source (e.g. Google, Ethnic News Watch, etc)",
    "Date of Publication",
    "Page # (if applicable, if not, write N/A)",
    "Type",
    "Link (paste to Google drive upload)",
    "Word Count",
]


def is_blank_page(page: fitz.Page) -> bool:
    """Return True if a PDF page contains neither extracted text nor embedded images."""
    return not page.get_text("text").strip() and not page.get_images()


def _non_empty_lines(page: fitz.Page) -> list[str]:
    return [ln.strip() for ln in page.get_text("text").splitlines() if ln.strip()]


def _matches_tier1_awn_header(lines: list[str]) -> bool:
    """Match modern Access World News / NewsBank top metadata block using 2-of-3 signal consensus."""
    if not lines:
        return False
    top5 = lines[:5]
    top20 = lines[:20]

    has_portal = any(re.search(r"(?:Access\s+Wor[l1I]d\s+News|NewsBank)", ln, re.I) for ln in top5)
    has_date = any(re.match(r"^Date\s*:\s*\S+", ln, re.I) for ln in top20)
    has_meta = any(re.match(r"^(?:Source|Word\s*Count)\s*:\s*\S+", ln, re.I) for ln in top20)
    return (int(has_portal) + int(has_date) + int(has_meta)) >= 2


def detect_article_page_ranges(doc: fitz.Document) -> tuple[list[list[int]], str]:
    """Detect article page groups in a single PDF using single-rule Tier 1 -> Tier 2 cascade.

    Rule policy:
    - Filter out pure blank pages first.
    - Tier 1 ('tier1_awn_header'): Scan all non-blank pages for modern Access World News headers.
      If >= 1 match is found, use ONLY Tier 1 across the entire document.
    - Tier 2 ('tier2_copyright_footer'): Only when Tier 1 finds 0 matches, split right after any
      page whose bottom 3 non-empty lines contain a Copyright / All rights reserved notice.
    """
    non_blank = [i for i, page in enumerate(doc) if not is_blank_page(page)]
    if not non_blank:
        return [], "empty"

    page_lines = {idx: _non_empty_lines(doc[idx]) for idx in non_blank}

    tier1_starts = [idx for idx in non_blank if _matches_tier1_awn_header(page_lines[idx])]
    if tier1_starts:
        starts = list(tier1_starts)
        if starts[0] != non_blank[0]:
            starts.insert(0, non_blank[0])
        rule_used = "tier1_awn_header"
    else:
        starts = [non_blank[0]]
        for pos in range(1, len(non_blank)):
            prev_idx = non_blank[pos - 1]
            tail = page_lines[prev_idx][-3:]
            if any(re.search(r"(?:^Copyright\b|All\s+rights\s+reserved\b)", ln, re.I) for ln in tail):
                starts.append(non_blank[pos])
        rule_used = "tier2_copyright_footer"

    pos_map = {page_idx: pos for pos, page_idx in enumerate(non_blank)}
    start_positions = [pos_map[s] for s in starts]

    ranges: list[list[int]] = []
    for i, s_pos in enumerate(start_positions):
        e_pos = start_positions[i + 1] if i + 1 < len(start_positions) else len(non_blank)
        ranges.append(non_blank[s_pos:e_pos])

    return ranges, rule_used


def split_pdf_to_temp(pdf_path: str, temp_dir: str, start_seq: int = 1) -> tuple[list[str], str]:
    """Split a PDF into per-article temporary PDF files inside `temp_dir`."""
    os.makedirs(temp_dir, exist_ok=True)
    slice_paths: list[str] = []

    with fitz.open(pdf_path) as src_doc:
        ranges, rule_used = detect_article_page_ranges(src_doc)
        seq = start_seq
        for page_indices in ranges:
            out_path = os.path.join(temp_dir, f"slice_{seq:04d}.pdf")
            out_doc = fitz.open()
            for p_idx in page_indices:
                out_doc.insert_pdf(src_doc, from_page=p_idx, to_page=p_idx)
            out_doc.save(out_path, deflate=True, garbage=3)
            out_doc.close()
            slice_paths.append(out_path)
            seq += 1

    return slice_paths, rule_used


def extract_deterministic_metadata(text: str, doc_type: str = "") -> dict[str, str]:
    """Extract deterministic metadata fields (Word Count, verbatim Date, Year, Page #)."""
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    top25 = lines[:25]

    # 1. Word Count (Column N): strict regex on 'Word Count: <N>', never word-counted manually
    word_count = ""
    m_wc = re.search(r"^\s*Word\s*Count\s*:\s*([\d,]+)\s*$", text or "", re.I | re.M)
    if m_wc:
        word_count = m_wc.group(1).replace(",", "").strip()

    # 2. Date of Publication (Column J): preserve verbatim string from PDF
    date_str = ""
    for ln in top25:
        m_date = re.match(r"^Date\s*:\s*(.+)$", ln, re.I)
        if m_date:
            date_str = m_date.group(1).strip()
            break

    if not date_str:
        months = (
            r"(?:Jan(?:uary|\.)?|Feb(?:ruary|\.)?|Mar(?:ch|\.)?|Apr(?:il|\.)?|May|"
            r"Jun(?:e|\.)?|Jul(?:y|\.)?|Aug(?:ust|\.)?|Sep(?:tember|t|\.)?|"
            r"Oct(?:ober|\.)?|Nov(?:ember|\.)?|Dec(?:ember|\.)?)"
        )
        for ln in lines[:8]:
            m_pipe = re.match(rf"^({months}\s+\d{{1,2}},\s*\d{{4}})\s*\|", ln, re.I)
            if m_pipe:
                date_str = m_pipe.group(1).strip()
                break

    # 3. Publication Year (Column F)
    pub_year = ""
    if date_str:
        m_yr = re.search(r"\b((?:19|20)\d{2})\b", date_str)
        if m_yr:
            pub_year = m_yr.group(1)

    # 4. Page # (Column K)
    page_num = ""
    for ln in top25:
        m_pg = re.match(r"^Page\s*:\s*(.+)$", ln, re.I)
        if m_pg:
            page_num = m_pg.group(1).strip()
            break

    if not page_num:
        lower_type = (doc_type or "").lower()
        if any(tok in lower_type for tok in ("blog", "transcript", "video", "web", "online")):
            page_num = "N/A"
        else:
            top3_joined = " ".join(lines[:3])
            m_cit_pg = re.search(r"-\s*page\s+([A-Za-z0-9\-]+)\b", top3_joined, re.I)
            if m_cit_pg:
                page_num = m_cit_pg.group(1).strip()

    return {
        "word_count": word_count,
        "date_of_publication": date_str,
        "publication_year": pub_year,
        "page_number": page_num,
    }


def find_csv_header_row(rows: list[list[str]]) -> int:
    """Return 0-based index of the header row matching Article Title + Author Last Name (default 0)."""
    for idx, row in enumerate(rows[:15]):
        if len(row) >= 2:
            c0 = row[0].strip().lower()
            c1 = row[1].strip().lower()
            if c0 in ("article title", "articles title") and "author" in c1:
                return idx
    return 0


def read_csv_rows(csv_path: str) -> list[list[str]]:
    """Read CSV rows using utf-8-sig -> utf-8 -> gbk encoding fallback."""
    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            with open(csv_path, mode="r", encoding=enc, newline="") as f:
                return list(csv.reader(f))
        except UnicodeDecodeError:
            continue
    with open(csv_path, mode="r", encoding="utf-8", errors="ignore", newline="") as f:
        return list(csv.reader(f))


def load_or_init_target_csv(csv_path: str) -> tuple[list[list[str]], int, int]:
    """Load an existing CSV (or create header rows) and return (rows, header_idx, next_write_idx).

    `next_write_idx` points right after the last non-empty row in Columns A–N, ignoring
    trailing blank placeholder rows exported by spreadsheets (e.g. Rows 8–187 in sample.csv).
    """
    if os.path.exists(csv_path):
        rows = read_csv_rows(csv_path)
    else:
        rows = []

    if not rows:
        rows = [list(STANDARD_CSV_HEADER)]
        return rows, 0, 1

    header_idx = find_csv_header_row(rows)
    last_filled_idx = header_idx
    for idx in range(header_idx + 1, len(rows)):
        if any(cell.strip() for cell in rows[idx][:14]):
            last_filled_idx = idx

    return rows, header_idx, last_filled_idx + 1


def write_article_row_a_to_n(
    rows: list[list[str]],
    write_idx: int,
    values_a_to_n: list[Any],
) -> None:
    """Write the 14 columns A–N into `rows[write_idx]`, expanding `rows` or columns as needed."""
    while len(rows) <= write_idx:
        rows.append([""] * 14)

    target_row = rows[write_idx]
    if len(target_row) < 14:
        target_row.extend([""] * (14 - len(target_row)))

    for col_i in range(14):
        val = values_a_to_n[col_i] if col_i < len(values_a_to_n) else ""
        target_row[col_i] = "" if val is None else str(val)
