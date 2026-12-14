import os
import re
import csv
import requests

# --- 1. Path and Configuration Initialization ---
CSV_PATH = "./list.csv"
OUTPUT_DIR = "./original"

if not os.path.exists(OUTPUT_DIR):
    os.makedirs(OUTPUT_DIR)

# Simulated browser User-Agent to avoid Google Drive blocking automated requests
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

def col_to_index(col_str: str) -> int:
    """Converts Excel-style column letters (e.g., A, E, M, AA) into 0-based Python indices."""
    col_str = col_str.strip().upper()
    idx = 0
    for char in col_str:
        if not ('A' <= char <= 'Z'):
            raise ValueError(f"Invalid column letter: {col_str}")
        idx = idx * 26 + (ord(char) - ord('A') + 1)
    return idx - 1

def prompt_input(prompt_text: str, default_val: str, validator=None):
    """Interactive command-line prompt supporting default values (via Enter) and input validation."""
    while True:
        user_val = input(f"{prompt_text} [Default: {default_val}]: ").strip()
        if not user_val:
            user_val = default_val
        
        if validator:
            try:
                return validator(user_val)
            except Exception as e:
                print(f"⚠️ Invalid input: {e}. Please try again.")
        else:
            return user_val

def _extract_drive_confirm_params(html_text: str, file_id: str) -> dict[str, str]:
    """Extract hidden confirmation tokens (uuid, confirm, at) from Drive virus-scan HTML."""
    params = {"id": file_id, "export": "download", "confirm": "t"}
    for field in ("confirm", "uuid", "at"):
        m = re.search(
            rf'<input[^>]*\bname=["\']{field}["\'][^>]*\bvalue=["\']([^"\']+)["\']',
            html_text,
            re.I,
        ) or re.search(
            rf'<input[^>]*\bvalue=["\']([^"\']+)["\'][^>]*\bname=["\']{field}["\']',
            html_text,
            re.I,
        )
        if m and m.group(1).strip():
            params[field] = m.group(1).strip()
    return params


def download_file_from_google_drive(drive_url: str, save_path: str):
    """Streams and downloads a file via the Google Drive open export endpoint."""
    match = re.search(r"/d/([a-zA-Z0-9_-]+)", drive_url or "") or re.search(
        r"[?&]id=([a-zA-Z0-9_-]+)", drive_url or ""
    )
    if not match:
        return False, "Unsupported Google Drive URL format"

    file_id = match.group(1)
    primary_url = f"https://docs.google.com/uc?export=download&id={file_id}"
    confirm_url = "https://drive.usercontent.google.com/download"
    part_path = f"{save_path}.part"

    session = requests.Session()
    try:
        r = session.get(primary_url, headers=HEADERS, stream=True, timeout=30)
        if r.status_code == 200 and "text/html" in (r.headers.get("Content-Type", "") or "").lower():
            html_chunks = []
            total_read = 0
            for chunk in r.iter_content(chunk_size=16384):
                if chunk:
                    html_chunks.append(chunk)
                    total_read += len(chunk)
                    if total_read >= 262144:
                        break
            html_text = b"".join(html_chunks).decode("utf-8", errors="ignore")
            r.close()
            params = _extract_drive_confirm_params(html_text, file_id)
            r = session.get(confirm_url, params=params, headers=HEADERS, stream=True, timeout=30)

        try:
            if r.status_code == 200:
                content_type = (r.headers.get("Content-Type", "") or "").lower()
                if "text/html" in content_type:
                    return (
                        False,
                        "Received HTML page instead of file (ensure Google Drive link sharing is 'Anyone with the link')",
                    )
                with open(part_path, "wb") as f:
                    for chunk in r.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                os.replace(part_path, save_path)
                return True, "Success"
            elif r.status_code == 403:
                return False, "403 Forbidden (Google Drive rate limit reached; please retry later)"
            else:
                return False, f"HTTP status code: {r.status_code}"
        finally:
            r.close()
    except Exception as e:
        return False, str(e)
    finally:
        session.close()
        if os.path.exists(part_path):
            try:
                os.remove(part_path)
            except OSError:
                pass


def _read_csv_rows(csv_path: str) -> list[list[str]]:
    for enc in ("utf-8-sig", "utf-8", "gbk", "latin-1"):
        try:
            with open(csv_path, mode="r", encoding=enc, newline="") as f:
                return list(csv.reader(f))
        except UnicodeDecodeError:
            continue
    with open(csv_path, mode="r", encoding="utf-8", errors="ignore", newline="") as f:
        return list(csv.reader(f))


def _is_header_row(row: list[str]) -> bool:
    norm = [str(c).lstrip("\ufeff").strip().lower() for c in row]
    if "author last name" in norm or "newspaper/publisher" in norm:
        return True
    if len(norm) >= 2 and norm[0] in ("article title", "articles title") and "author" in norm[1]:
        return True
    return False


# --- 2. Main Batch Processing Pipeline ---
def main():
    print("=" * 50)
    print("📥 Google Drive Batch Streaming Downloader")
    print("=" * 50)

    # 1. Interactive parameter setup
    check_col_name = prompt_input(
        "Enter column letter to check for non-empty status (e.g., E)",
        default_val="E",
        validator=lambda x: x.strip().upper() if x.strip().isalpha() else (_ for _ in ()).throw(ValueError("Must be alphabetic letters only"))
    )
    check_col_idx = col_to_index(check_col_name)

    link_col_name = prompt_input(
        "Enter column letter containing Google Drive links (e.g., M)",
        default_val="M",
        validator=lambda x: x.strip().upper() if x.strip().isalpha() else (_ for _ in ()).throw(ValueError("Must be alphabetic letters only"))
    )
    link_col_idx = col_to_index(link_col_name)

    def validate_start_row(val: str) -> int:
        n = int(val)
        if n < 0:
            raise ValueError("Starting row index cannot be negative")
        return n

    # Row indices follow standard Excel 1-based numbering; entering 0 or 1 starts from the beginning
    start_row = prompt_input(
        "Enter starting row number (0 or 1 starts from row 1)",
        default_val="1",
        validator=validate_start_row
    )
    effective_start_row = 1 if start_row <= 0 else start_row

    print("\n⚙️ Execution Configuration:")
    print(f"  - Validation column: {check_col_name} (index {check_col_idx})")
    print(f"  - Link column:       {link_col_name} (index {link_col_idx})")
    print(f"  - Starting from row: {effective_start_row}\n")

    # 2. Read and parse local CSV
    print(f"📖 Reading CSV file: {CSV_PATH}")
    if not os.path.exists(CSV_PATH):
        print(f"❌ Error: {CSV_PATH} not found in the current directory.")
        return

    download_count = 0
    skip_count = 0
    fail_count = 0

    rows = _read_csv_rows(CSV_PATH)

    required_min_cols = max(check_col_idx, link_col_idx) + 1

    for idx, row in enumerate(rows, start=1):
        # Skip rows before the specified starting row
        if idx < effective_start_row:
            continue

        # Filter out empty rows
        if not row or "".join(row).strip() == "":
            print(f"👻 Row [{idx}]: Empty row detected, skipped.")
            continue

        # Identify and skip header rows
        if _is_header_row(row):
            print(f"📋 Row [{idx}]: Header row detected, skipped.")
            continue

        # Boundary check: ensure the row has enough columns
        if len(row) < required_min_cols:
            print(f"⚠️ Row [{idx}]: Insufficient columns ({len(row)} < {required_min_cols}), skipped.")
            continue

        check_val = row[check_col_idx].strip()
        drive_link = row[link_col_idx].strip()

        # Core download condition: check column is non-empty
        if check_val:
            if not drive_link:
                print(f"⚠️ Row [{idx}]: Column {check_col_name} is valid, but Column {link_col_name} link is empty. Skipped.")
                continue

            # Naming format: 001.pdf, 002.pdf, etc. (:03d format preserved)
            new_filename = f"{idx:03d}.pdf"
            file_save_path = os.path.join(OUTPUT_DIR, new_filename)

            # Check if file already exists locally (resume capability)
            if os.path.exists(file_save_path):
                print(f"⏭️ Row [{idx}]: {new_filename} already exists locally. Skipped.")
                skip_count += 1
                continue

            # Execute streaming download
            print(f"🚀 Downloading Row [{idx}] ──> Saving as: {new_filename}...")
            success, message = download_file_from_google_drive(drive_link, file_save_path)
            
            if success:
                download_count += 1
                print(f"   └─ ✅ Download completed.")
            else:
                fail_count += 1
                print(f"   └─ ❌ Download failed: {message}")

    print("\n" + "=" * 40)
    print("🎉 Batch download task completed!")
    print(f"   - Successfully downloaded: {download_count} file(s)")
    print(f"   - Skipped (already exist): {skip_count} file(s)")
    print(f"   - Failed downloads:         {fail_count} file(s)")
    print(f"📂 Output directory: {OUTPUT_DIR}")
    print("=" * 40)

if __name__ == "__main__":
    main()