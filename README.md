# Tribe News Extractor, Filter & MMIWG Semantic Coding Suite

An end-to-end, open-source archival research monorepo designed for collecting Indigenous/tribal newspaper archives, performing OCR and keyword filtering, highlighting named entities in PDFs, and executing LLM-assisted qualitative & quantitative coding (with a focus on Missing and Murdered Indigenous Women and Girls — MMIWG — media coverage research).

> [!TIP]
> **Looking to run the pre-built desktop apps (`.exe` / `.app`) without installing Python?**
> See the **[End-User Guide (docs/USER_GUIDE.md)](./docs/USER_GUIDE.md)** for Release downloads, UI screenshots, and step-by-step researcher instructions.
> Sample anonymized newspaper PDFs and demo CSVs for testing are reserved under **[examples/](./examples/README.md)**.

---

## Architecture Overview

```mermaid
%%{init: {
  "theme": "base",
  "themeVariables": {
    "primaryColor": "#2563eb",
    "primaryTextColor": "#ffffff",
    "primaryBorderColor": "#1d4ed8",
    "lineColor": "#8b949e",
    "secondaryColor": "#161b22",
    "tertiaryColor": "#21262d"
  },
  "flowchart": {
    "curve": "basis",
    "padding": 10,
    "nodeSpacing": 25,
    "rankSpacing": 40
  }
}}%%

flowchart LR
    classDef stageBox fill:transparent,stroke:#8b949e,stroke-width:1.5px,stroke-dasharray: 4 4,rx:8,ry:8
    classDef coreNode fill:#2563eb,stroke:#1d4ed8,stroke-width:1.5px,color:#ffffff,rx:6,ry:6
    classDef toolNode fill:#0d9488,stroke:#0f766e,stroke-width:1.5px,color:#ffffff,rx:6,ry:6
    classDef sharedNode fill:#475569,stroke:#334155,stroke-width:1.5px,color:#ffffff,rx:6,ry:6
    classDef dbNode fill:#d97706,stroke:#b45309,stroke-width:2px,color:#ffffff
    subgraph LeftCol[" "]
        direction TB
        subgraph S1["<b>Stage 1 · Collection</b>"]
            A["<b>pipeline/01_scraping</b><br/><sub>Scraper Templates &<br/>Keyword Filters</sub>"]:::coreNode
        end
        H["<b>Shared Core: core/</b><br/><sub>prompts.py · pdf_utils.py<br/>ner_highlighter.py<br/><i>Powers Assist & Coders</i></sub>"]:::sharedNode
    end
    subgraph S2["<b>Stage 2 · Screening & Fast-Track</b>"]
        direction TB
        HL["<b>Highlighter Assist</b><br/><sub>apps/highlighter_desktop · reader_web<br/>NER Highlighting + NewsBank Metadata</sub>"]:::toolNode
        B1["<b>Manual Screening</b><br/><sub>Read & Save Approved Links<br/>to Google Sheets / CSV</sub>"]:::coreNode
        B2["<b>Screening Aid / Fast-Track</b><br/><sub>Input PDF or Text Directly<br/>for Small Sets</sub>"]:::coreNode

        HL -.->|"Assists"| B1
        HL -.->|"Assists"| B2
    end
    subgraph S3["<b>Stage 3 · Download & OCR</b>"]
        direction TB
        C["<b>apps/drive_downloader</b><br/><sub>Download Screened PDFs<br/>as 001.pdf...</sub>"]:::coreNode
        D["<b>apps/ocr_desktop &<br/>02_preprocessing</b><br/><sub>Batch OCR, Rename & Merge</sub>"]:::coreNode
        C --> D
    end
    subgraph S4["<b>Stage 4 · LLM Coding</b>"]
        direction TB
        E["<b>apps/batch_coder</b><br/><sub>Mode 1: Split & Ingest (Cols A–N)<br/>Mode 2: Code CSV (Part 1–4 / Schema)</sub>"]:::coreNode
        G["<b>apps/single_coder_desktop</b><br/><sub>Single-Doc Coding (Part 1–4 & A–N)<br/>+ Verbatim Evidence Cross-Ref</sub>"]:::coreNode
    end
    OUT[("<b>Final Coded CSV /<br/>Research Database</b>")]:::dbNode
    A --> B1
    A --> B2
    B1 --> C
    D --> E
    D --> G
    B2 ==>|"Fast-Track"| G
    E -->|"Auto-Written"| OUT
    G -->|"Manual Backfill"| OUT
    class S1,S2,S3,S4 stageBox
    style LeftCol fill:transparent,stroke:none
```

---

## Repository Structure

```text
├── core/                         # Shared core modules (Single Source of Truth)
│   ├── prompts.py                # Unified Part 1–4 & Articles (A–N) MMIWG Codebook
│   ├── article_splitter.py       # Two-tier multi-PDF splitter, metadata parser & A–N appender
│   ├── schema_coder.py           # Custom .json/.yaml schema loader & CSV cell mapper
│   ├── llm_client.py             # Unified Gemini Cloud API + Local LLM (Ollama/llama.cpp) client
│   ├── macos_runtime.py          # macOS FilePicker entitlements, TCC Info.plist & CWD helpers
│   ├── pdf_utils.py              # PyMuPDF text extraction, path cleaning & NewsBank metadata parser
│   └── ner_highlighter.py        # spaCy NER PDF annotation engine
│
├── apps/                         # Desktop & Web applications (packaged via CI or run from source)
│   ├── drive_downloader/         # Flet desktop app for batch Google Drive PDF downloads
│   ├── ocr_desktop/              # Flet desktop app for batch OCR (Built-in RapidOCR + optional brew/winget)
│   ├── batch_coder/              # Flet desktop app for multi-threaded CSV + PDF/TXT coding
│   ├── single_coder_desktop/     # Flet desktop app for single-article coding with verbatim evidence cross-ref
│   ├── highlighter_desktop/      # Flet desktop app for PDF NER highlighting (on-demand sm/md/lg models)
│   └── reader_web/               # Streamlit web highlighter (en_core_web_trf; source/ZIP install required)
│
├── assets/                       # Unified desktop app icons (1024x1024 PNG & multi-layer .ico)
├── pipeline/                     # Researcher CLI & batch automation scripts
│   ├── 01_scraping/              # Scraper templates, HTML extractor, keyword/microfilm filters & OS scripts
│   └── 02_preprocessing/         # CSV downloader, file renamer, batch OCR & PDF->MD scripts
│
├── examples/                     # Sample anonymized newspaper PDFs & demo CSVs for testing
├── legacy/                       # Archived scripts kept for historical reference
├── scripts/                      # Build tooling (flet_pack.py macOS entitlements wrapper)
├── docs/                         # End-User Guide, schema spec, screenshots & visual assets
└── .github/workflows/            # CI/CD build workflows (flet pack 1.1.4+)
```

---

## Part 1: Applications Architecture & Build Targets (`apps/`)

All applications share the canonical codebook and PDF/NER utilities in `core/`, and all five desktop applications use a unified **Flet (`1.1.4+`)** UI with matching icons in `assets/icons/`. They are compiled into standalone `.exe` (Windows), `.app` (macOS, packaged via [`scripts/flet_pack.py`](./scripts/flet_pack.py) to preserve FilePicker entitlements and TCC `Info.plist` keys), and x86_64 Linux binaries (Ubuntu / Debian / Chromebook Crostini) via [`.github/workflows/build_apps.yml`](./.github/workflows/build_apps.yml); end-users do not need Python or `pip` to run them.

| Module | Framework | Entry Point | Release Binary | Technical Notes |
| :--- | :--- | :--- | :--- | :--- |
| `apps/drive_downloader` | Flet (`1.1.4+`) | `main.py` | `DriveDownloader` | Streams public Google Drive links (`/file/d/` & `open?id=`, with large-file `uuid` confirmation & HTML-wall rejection) from BOM-safe CSV into zero-padded `001.pdf` files. |
| `apps/ocr_desktop` | Flet (`1.1.4+`) | `main.py` | `OCRProcessor` | Hybrid OCR engine (`ocr_engine.py`): ships zero-dependency `RapidOCR` + `PyMuPDF` fallback for machines without Homebrew/winget, and auto-upgrades to `Ghostscript + OCRmyPDF` or `Tesseract` when installed (with one-click `brew`/`winget` installer). |
| `apps/batch_coder` | Flet (`1.1.4+`) | `main.py` | `BatchCoder` | Dual-mode archival batch coder (`Gemini Cloud API` + `Local LLM` via Ollama/`llama.cpp`): **Mode 1** splits multi-document PDFs (`tier1_awn_header` / `tier2_copyright_footer`), screens relevance, fills CSV Columns `A–N`, and names saved PDFs by CSV row (`0008.pdf`); **Mode 2** codes existing rows with built-in `Part 1–4`, `.txt` prompts, or `.json`/`.yaml` schemas ([schema spec](./docs/BATCH_SCHEMA.md)) using atomic CSV writes. |
| `apps/single_coder_desktop` | Flet (`1.1.4+`) | `main.py` | `SingleCoder` | Fast-track single-article coder (`Gemini Cloud API` + `Local LLM` via Ollama/`llama.cpp`) using `WEB_PROMPTS`, `BATCH_PROMPTS`, `Articles (A-N)`, or custom `.txt` prompts with live verbatim quote verification and JSON export. |
| `apps/highlighter_desktop` | Flet (`1.1.4+`) | `main.py` | `Highlighter` | On-demand `en_core_web_sm` / `md` / `lg` wheel downloader (`model_manager.py`, no `pip` required in frozen binaries); stores models in `~/Documents/MMIWG_Models` (user-configurable) and extracts 11-column NewsBank metadata. |
| `apps/reader_web` | Streamlit | `semantic_highlighter.py` | *Source / ZIP only* | Retained for `en_core_web_trf` (PyTorch + ~500 MB weights, too large for `.exe`/`.app` bundling). |

### Running Desktop Apps from Source (Developers)

To run or debug any desktop app locally from Python source:

```bash
pip install -r apps/<app_name>/requirements.txt
PYTHONPATH=. python apps/<app_name>/main.py
```

*(Replace `<app_name>` with `drive_downloader`, `ocr_desktop`, `batch_coder`, `single_coder_desktop`, or `highlighter_desktop`. Builds for Windows, macOS, and Linux can be triggered manually via `Actions → Build Cross-Platform Desktop Apps`.)*

### Running `apps/reader_web` (`en_core_web_trf` Transformer Model)

Because `en_core_web_trf` requires PyTorch and ~500 MB transformer weights, `apps/reader_web` is run locally from a cloned repository or downloaded ZIP:

1. **Clone or Download ZIP**: `git clone https://github.com/ZW-Duran/MMIWG-Archival-Coding-Suite.git` (or **Code → Download ZIP**).
2. **macOS**: Double-click `apps/reader_web/scripts/install_mac.command` to create `.venv`, install dependencies, and download `en_core_web_trf`, then launch with `run_highlighter_mac.command`.
   * *Permissions*: Executable permissions (`+x`) for all `.command` and `.sh` scripts are pre-configured in Git (`100755`). If you downloaded a ZIP archive and encounter a permission error, run:
     ```bash
     chmod +x apps/reader_web/scripts/*.command
     ```
     ![macOS terminal showing chmod +x command before double-clicking .command launcher scripts](./docs/chmod.png)
3. **Windows**: Double-click `apps/reader_web/scripts/install_win.bat`, then launch with `run_highlighter_win.bat`.
4. **Reverse Proxy / Public Deployment Note (Developers)**: The `Access Code` gate in `apps/reader_web/semantic_highlighter.py` is commented out by default for local use. If you deploy this Streamlit app behind a reverse proxy or expose it publicly, uncomment the `access_code` block in `semantic_highlighter.py` to require a password.

---

## Part 2: Data Collection & CLI Preprocessing Pipeline (`pipeline/`)

### Stage 1: Scraping & Filtering (`pipeline/01_scraping/`)

| Module / Script | Target / Purpose |
| :--- | :--- |
| `scrapers/html_clipboard_extract.py` | Extracts PDF links from raw HTML snippets or clipboard source. |
| `scrapers/templates/yearly_archive_template.py` | Developer template for scraping PDFs organized by per-year archive pages. |
| `scrapers/templates/paginated_archive_template.py` | Developer template for scraping PDFs across numbered pagination pages. |
| `scrapers/templates/seasonal_archive_template.py` | Developer template for scraping PDFs from year + season URL slugs. |
| `scrapers/templates/wp_uploads_bruteforce_template.py` | Developer template for probing WordPress `wp-content/uploads/` by sequential issue numbers or month/year filename patterns. |
| `scrapers/templates/wp_monthly_uploads_template.py` | Developer template for probing WordPress `wp-content/uploads/YYYY/MM/` monthly directories. |
| `filters/keyword_filter.py` | Multiprocessing PyMuPDF filter matching gender/violence/Indigenous/MMIWG regex rules and highlighting hits. |
| `filters/microfilm_filter.py` | Preserves subdirectory hierarchy while filtering and highlighting scanned microfilm PDFs. |
| `scripts/check_links.sh` | Verifies HTTP 200 status for extracted `pdf_links.txt` entries. |

Platform-specific one-click wrappers are organized under `pipeline/01_scraping/scripts/mac_linux/` and `pipeline/01_scraping/scripts/windows/`, with runtime folders (`original/`, `relevant/`, `ocred/`) under `pipeline/01_scraping/workspace/`.

---

### Stage 2: CLI Preprocessing & OCR (`pipeline/02_preprocessing/`)

| Script | Purpose |
| :--- | :--- |
| `download_from_csv.py` | CLI script to download screened Google Drive PDFs from `list.csv`. |
| `rename_numbered_pdfs.py` | Normalizes `highlighted_<N>_document.pdf` filenames to zero-padded `001.pdf` format. |
| `highlight_ner.py` | Batch multiprocessing spaCy NER highlighter (`./ocred` → `./highlighted`). |
| `scripts/ocr_batch.command` / `.sh` / `.bat` | CLI `ocrmypdf` batch runners for converting scanned PDFs into searchable text PDFs. |
| `scripts/ocr_and_merge.command` | Runs parallel `ocrmypdf` on `./upload` and merges per-folder PDFs via `pdfunite`. |
| `scripts/pdf_to_markdown.command` | Batch converts OCRed PDFs to Markdown for downstream text processing. |

---

## Shared Core & Legacy Code

* **`core/prompts.py`**: Contains the canonical **Part 1–4** and **Articles (A–N)** codebook definitions (`BATCH_PROMPTS`, `WEB_PROMPTS`, `ARTICLES_INGEST_PROMPT`, and `PART_DESCRIPTIONS`). Any updates to variable definitions or exclusion criteria should be made here once so all apps stay synchronized.
* **`core/article_splitter.py`**: Two-tier single-rule multi-document PDF splitter (`tier1_awn_header` → `tier2_copyright_footer`), blank-page filter, deterministic `Word Count` / verbatim `Date` / `Page #` extractor, and header-aware CSV Columns `A–N` appender.
* **`core/schema_coder.py`**: Loads, validates, and applies custom `.json`/`.yaml` coding schemas (`prompt_file`, `presence_column`, `skip_if_filled_column`, and dot-path `mappings` — see [docs/BATCH_SCHEMA.md](./docs/BATCH_SCHEMA.md)).
* **`core/llm_client.py`**: Unified LLM backend adapter supporting both `google-genai` Cloud API and local Ollama / OpenAI-compatible (`llama.cpp`, LM Studio) endpoints, plus `extract_last_json_object()` for CoT-safe JSON parsing.
* **`core/macos_runtime.py` & `scripts/flet_pack.py`**: Preserves macOS `FilePicker` entitlements (`user-selected.read-write`, `disable-library-validation`), injects TCC `Info.plist` folder usage descriptions on inner/outer `.app` bundles, and switches Finder's read-only `/` launch directory to `~`.
* **`core/pdf_utils.py`**: Shared PyMuPDF text extraction, `~`-aware path sanitization, BOM-safe CSV helpers, and 11-column NewsBank metadata parser.
* **`core/ner_highlighter.py`**: Shared spaCy NER PDF annotation engine used by `highlighter_desktop` and `reader_web`.
* **`legacy/`**: Contains superseded scripts (`streamlit_app.py`, `ollama_batch_coder.py`, and `cloud_templates/`) preserved strictly for historical reference.

---

## Important Notices & Data Integrity

> [!CAUTION]
> **API Key Security**: Never commit or share your Google Gemini API keys. Always paste keys at runtime in the GUI sidebar or configure them via environment variables.

> [!WARNING]
> **CSV Backups & Rate Limits**: `apps/batch_coder` writes results back to your target CSV file. Always keep a backup of your master spreadsheet before starting a batch run, and monitor your Gemini API quota/rate limits.

> [!IMPORTANT]
> **Platform Support & Maintenance Scope**: This suite is maintained by a solo developer, with **Windows serving as the primary environment for full end-to-end workflow testing**. Packaged **macOS** and **Linux / Chromebook (`x86_64`)** builds undergo basic smoke checks to verify that the apps launch and load the UI, but they do not receive full pipeline regression testing on every release. Edge-case bugs or full-workflow stability issues on macOS and Linux cannot be completely ruled out—bug reports with logs and platform-specific PRs are always welcome.

> [!NOTE]
> **System Dependencies for CLI Batch OCR**: `pipeline/02_preprocessing/scripts/ocr_batch.*` and `ocr_and_merge.command` require `ocrmypdf`, `tesseract`, `ghostscript` (`gs`), and `poppler` (`pdfunite`) installed on your system. (For a zero-dependency GUI alternative, use the packaged `OCRProcessor` app from `apps/ocr_desktop`.)

---

## Acknowledgments

This software was developed in support of the MMIWG archival research project led by Dr. Rocha Beardall at the University of Washington. The author gratefully acknowledges the support of an Undergraduate Research Assistant Fellowship received during this research initiative.

---

## License

This project is licensed under the MIT License — see [LICENSE](LICENSE) for details.
