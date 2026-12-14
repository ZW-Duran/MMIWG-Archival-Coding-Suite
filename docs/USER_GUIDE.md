# End-User Guide — MMIWG Archival Reading & Coding Suite

Welcome! This guide is written for non-technical researchers, student assistants, and policy analysts who want to **use the desktop or web applications directly**—no programming experience or terminal commands required.

> [!TIP]
> **Developer / Researcher Pipeline**: If you are looking for web scrapers, OCR batch commands, or codebase architecture, see the main [README.md](../README.md).

---

## 1. Quick Start: Choosing the Right Tool

| What do you want to do? | Recommended Tool | Interface Type | Requires API Key? |
| :--- | :--- | :--- | :---: |
| **Download approved PDFs from a Google Sheet CSV** | **Drive Downloader** (`apps/drive_downloader`) | Desktop App | No |
| **Convert scanned PDFs in Folder A to searchable OCR PDFs in Folder B** | **Batch OCR Processor** (`apps/ocr_desktop`) | Desktop App | No |
| **Split multi-document PDFs (Cols `A–N`) or code hundreds of articles into CSV** | **Batch Coder** (`apps/batch_coder`) | Desktop App | Yes (Gemini or Local LLM) |
| **Code 1 article at a time (`Part 1–4` or `Articles (A-N)`) with evidence check** | **Single Coder** (`apps/single_coder_desktop`) | Desktop App | Yes (Gemini or Local LLM) |
| **Highlight people/locations in a PDF (no Python needed)** | **Semantic Highlighter Desktop** (`apps/highlighter_desktop`) | Desktop App | No |
| **Highlight PDFs using `en_core_web_trf` (full repo required)** | **Semantic Highlighter Web** (`apps/reader_web`) | Browser GUI | No |

---

## 2. Desktop Apps Setup (Windows, macOS & Linux / Chromebook)

### Downloading Pre-built Apps
Download the executable for your operating system from the repository's **Releases** tab (or GitHub Actions build artifacts):
* **Windows**: Download `DriveDownloader-Windows.exe`, `OCRProcessor-Windows.exe`, `BatchCoder-Windows.exe`, `SingleCoder-Windows.exe`, or `Highlighter-Windows.exe`. Double-click to run.
* **macOS**: Download `DriveDownloader-macOS.zip`, `OCRProcessor-macOS.zip`, `BatchCoder-macOS.zip`, `SingleCoder-macOS.zip`, or `Highlighter-macOS.zip`. Double-click to unzip `<AppName>.app`, then drag it to your **Applications** folder. *(When you first open a folder via the file picker, click **Allow** if macOS prompts for Desktop, Documents, or Downloads folder access.)*
* **Linux (Ubuntu / Debian / Chromebook Crostini x86_64)**: Download `DriveDownloader-Linux`, `OCRProcessor-Linux`, `BatchCoder-Linux`, `SingleCoder-Linux`, or `Highlighter-Linux`. Make the file executable and run it:
  ```bash
  chmod +x *-Linux
  ./SingleCoder-Linux
  ```
  * *Chromebook / Minimal Debian Note*: If file-picker dialogs or the GUI window need system GTK libraries, install them once in your Linux terminal:
    ```bash
    sudo apt update && sudo apt install -y libgtk-3-0 zenity
    ```
  * *ARM64 Chromebooks*: Pre-built Linux binaries target `x86_64`. On ARM64 Chromebooks, run directly from Python source (`pip install -r apps/<app_name>/requirements.txt && python apps/<app_name>/main.py`).

### First-Time OS Security Bypass (No Terminal Needed)
Because these open-source tools are built for academic research without a paid Apple/Microsoft commercial signature:
* **Windows**: If blue *Windows protected your PC* appears, click **More info** → **Run anyway**.
* **macOS**: If macOS reports that the app cannot be opened or is from an unidentified developer:
  * **macOS 15 (Sequoia) and newer**: Click **Done** on the popup, then open **System Settings → Privacy & Security**, scroll down to the **Security** section, and click **Open Anyway** (enter your Mac password if prompted).
  * **macOS 14 (Sonoma) and earlier**: Hold the **Control key** and click the `.app` icon (or right-click), select **Open** from the menu, then click **Open** in the confirmation dialog.

### Getting a Google Gemini API Key (or Using a Local LLM)
For the coding tools (`BatchCoder` and `SingleCoder`), you can choose between two backends:
* **Gemini Cloud API (Recommended for Speed & Accuracy)**:
  1. Open [Google AI Studio](https://aistudio.google.com/) in your browser and sign in with any Google account.
  2. Click **Get API key** → **Create API key**.
  3. Copy the key string and keep it safe. In both `BatchCoder` and `SingleCoder`, you can optionally enter **two keys** (Key 1 and Key 2) to alternate requests across odd/even rows, doubling your throughput and reducing rate-limit pauses.
* **Local LLM (`Ollama / llama.cpp`, 100% Offline & Free)**:
  If you run [Ollama](https://ollama.com/), `llama.cpp`, or LM Studio on your own machine, switch **LLM Backend** to **Local LLM (Ollama / llama.cpp)**, leave or enter your server URL (default `http://localhost:11434`), and click **Detect Local Models** — no API key required.

---

## 3. App Guides

### App 1: Drive Downloader (`DriveDownloader`)

**Purpose**: Reads your Google Sheets screening CSV and downloads every approved PDF from its Google Drive link.

#### How It Works (Automatic & Smart)
* **Automatic Header & Blank Row Skipping**: You do **not** need to count or specify row numbers. The app automatically detects and skips header rows (including UTF-8 BOM exports from Excel/Sheets and both `"Article Title"` or `"Author Last Name"` layouts) and empty lines.
* **Reliable Google Drive Link Handling**: Supports both `/file/d/...` and `open?id=...` links, automatically handles large-file (>100 MB) Google Drive virus-scan confirmation tokens, rejects HTML login walls (preventing corrupt `.pdf` saves), and downloads atomically via `.part` temporary files.
* **Smart Filter & Resume Logic**:
  * **To Download**: If the **Check Column** has a mark (e.g., `1`, `x`, `YES`) and the PDF does not exist locally yet, it downloads the file.
  * **Auto-Skip**: If both the Check Column and Link Column are blank, or if the PDF was already downloaded in a previous session, it is safely skipped without re-downloading.
  * **Start Row (Optional)**: Defaults to `1`. Leave it as `1` to scan from the top, or enter a specific row (e.g., `150`) only if you wish to skip earlier rows completely.

#### File Naming Convention (`000` Format)
The downloader automatically names files using **three-digit zero-padded row indices** (e.g., Row 2 becomes `002.pdf`, Row 35 becomes `035.pdf`, Row 104 becomes `104.pdf`). This exact format is required for downstream batch coding tools.

#### Step-by-Step
1. Export your Google Sheet as a CSV file (`File → Download → Comma Separated Values (.csv)`).
2. Launch **DriveDownloader**.
3. Click **Browse** next to *CSV File Path* and select your `.csv`.
4. Click **Browse** next to *Output Folder* to choose where PDFs should be saved.
5. Enter your column letters:
   * **Check Column** (e.g., `C`): Column containing your human screening decision.
   * **Link Column** (e.g., `F`): Column containing the Google Drive sharing links.
6. Click **Start Download**.

![Drive Downloader interface showing CSV selection, output folder, column letters, and progress bar](./drive_downloader_ui.png)

> [!NOTE]
> **Google Drive Permissions**: Ensure your Google Drive links are set to *"Anyone with the link can view"*. If private, Google will return a `403 Forbidden` error.

---

### App 2: Batch OCR Processor (`OCRProcessor`)

**Purpose**: Run this step **after `DriveDownloader` and before `BatchCoder`** to batch-convert scanned or image-only PDFs from **Folder A** (e.g., `original/`) into searchable text PDFs in **Folder B** (e.g., `ocred/`).

#### Zero-Dependency Built-In OCR vs. System OCR Tools
* **Works Immediately Without Homebrew or Admin Installs**: Includes a built-in offline OCR engine (`RapidOCR` + `PyMuPDF`) that works straight out of the `.exe` / `.app` even on Macs without Homebrew/Xcode.
* **Optional System OCR Upgrade (`Ghostscript` + `Tesseract` + `OCRmyPDF`)**: If you want `OCRmyPDF` archival compression, click **Install System OCR Tools (apt / brew / winget)** inside the app:
  * **Windows**: Automatically installs `Tesseract OCR` and `Ghostscript` via `winget` (auto-accepting license prompts).
  * **macOS**: Uses Homebrew (`NONINTERACTIVE=1`) if already installed, or opens Terminal to guide Homebrew + `OCRmyPDF` setup.
  * **Linux (Ubuntu / Debian / Chromebook)**: Uses `pkexec apt-get` when available, or prints `sudo apt update && sudo apt install -y tesseract-ocr ghostscript ocrmypdf`.

#### Step-by-Step
1. Launch **OCRProcessor**.
2. Leave **OCR Engine Mode** on **Auto** (automatically picks `Ghostscript + OCRmyPDF` if installed, else `Tesseract`, else **Built-in Offline OCR**).
3. Click **Browse** next to **Input Folder (Folder A)** and choose your downloaded PDFs folder.
4. Click **Browse** next to **Output Folder (Folder B)** and choose where searchable PDFs should be saved.
5. Keep **Skip files already present in Output Folder (Resume Mode)** checked so interrupted runs resume seamlessly.
6. Click **Start Batch OCR**. Once finished, point **BatchCoder** to **Folder B**.

![Batch OCR Processor interface showing Folder A to Folder B selection, engine mode, and live progress log](./ocr_desktop_ui.png)

---

### App 3: Batch Coder (`BatchCoder`)

**Purpose**: Dual-mode batch automation tool supporting both **Mode 1: Split & Ingest Multi-Document PDFs (Columns `A–N`)** and **Mode 2: Code Existing CSV Rows (`Part 1–4` or Custom Schema)**, using either **Gemini Cloud API** or a **Local LLM (`Ollama / llama.cpp`)**.

#### Mode 1: Split & Ingest Multi-Document PDFs (Columns `A–N`)
Use this when you download multi-article PDF packets (e.g., from Access World News / NewsBank), OCR them via **OCRProcessor**, and want to split, filter for relevance, extract bibliographic columns `A–N`, and save row-numbered PDFs in one pass:
1. Switch the top selector to **Mode 1: Split & Ingest PDFs (Cols A–N)**.
2. Click **Pick PDF** (for a single multi-document PDF) or **Pick Folder** (for multiple OCRed PDFs).
3. Select your **Target CSV Path** using **Pick CSV** (to append to an existing spreadsheet) or **Pick Folder** (to create a new CSV in that folder; automatically skips header rows and blank trailing rows) and select your **Relevant PDFs Output Folder** (e.g., `./relevant`).
4. Fill in the required batch metadata shown on your download source:
   * **Newspaper / Publisher (`Col E` *)** and **Type (`Col L` *)** (e.g., `Newspaper`, `Blog`, `Video Transcript`).
   * **News Source (`Col I`)** (defaults to `Access World News`) and optional **Publication Location (`Col G`)** (`City, County, ST` — leave blank if you want the LLM to infer it).
5. Click **Start Split & Ingest (Cols A–N)**:
   * Irrelevant articles (e.g., male-only cases or fictional reviews) are automatically skipped and never written to CSV.
   * Each relevant article is saved directly as `0008.pdf` (4-digit CSV row number) inside your output folder, with `Link (Col M)` left blank for Google Drive upload later, and `Word Count (Col N)` extracted verbatim only when printed in the article.
   * Temporary split slices (`_temp_split`) are deleted automatically when finished (toggle via the checkbox if you want to inspect them).

#### Mode 2: Code Existing CSV (`Part 1–4` / Custom Schema)

##### ⚠️ File Naming Requirement (`0008` or `008`)
The matching engine looks for files using the **4-digit (`0008`) or 3-digit (`008`) zero-padded row prefix**:
* ✅ Supported: `0008.pdf`, `008.txt`, `001.pdf`, `002_document.txt`, `002 Press.pdf`
* ❌ Not Recognized: `1.pdf`, `2.txt`, `article_20.pdf`
*(If your files are named `1.pdf` or `highlighted_1_document.pdf`, use the renaming utility in `pipeline/02_preprocessing/rename_numbered_pdfs.py` first).*

> [!TIP]
> If both `002.txt` and `002.pdf` exist in your folder, `BatchCoder` **automatically prioritizes `.txt`**, ensuring the cleanest raw text without PDF formatting artifacts.

##### Smart Resume & Skip Logic
* **How Rows Are Selected**: For each row below the detected `Article Title` header, `BatchCoder` checks two conditions:
  1. **Presence Check (Column `E`)**: Must be **non-empty** (typically a column that is always filled whenever an article file exists and needs coding).
  2. **Target Coding Column Check**: The first output column for the selected Part (e.g., `mmiwg_mentioned` for Part 1) must be **empty**.
* **Never Overwrites Existing Work**: If the target coding column already has a value, the row is automatically skipped. You can safely stop and resume anytime.
* **Pro Tip (Batch-Skipping Unwanted Rows with Formulas)**: In Google Sheets or Excel, you can use a formula to intentionally pre-fill the target coding column on unwanted rows (e.g., with `"SKIP"` or `"N/A"`). Because those cells are no longer empty, `BatchCoder` will automatically skip them without wasting API calls.
* **Start Row**: Defaults to `0` (or `1`), which tells the app to check the entire spreadsheet below the header row and only process un-coded rows.

##### Step-by-Step (Mode 2)
1. Switch the top selector to **Mode 2: Code Existing CSV (Part 1–4 / Schema)**.
2. **File Paths**:
   * **Input CSV**: Click **Browse** to select your source CSV.
   * **Output CSV**: Click **Pick CSV** to select/resume an existing output CSV safely (without overwriting/truncating), or **Pick Folder** to save a new CSV file inside a chosen folder.
   * **Source Files Directory**: Click **Browse** to select the folder containing your `0008.pdf` / `001.txt` / `001.pdf` files.
3. **Coding Configuration**:
   * **LLM Backend**: Choose **Gemini Cloud API** or **Local LLM (Ollama / llama.cpp)**.
   * **Coding Part (CSV Column Mapping)**: Select one of the four built-in codebook parts (each option displays a full summary of its coded variables):
     * `Part 1` — MMIWG Themes & Framing
     * `Part 2` — Institutional & Legal Actors
     * `Part 3` — Experts & Community Voices
     * `Part 4` — Victims & Suspects Demographics
   * **Custom Prompt (Optional)**: Click **Load Custom Prompt (.txt)** to override the built-in codebook instructions with your own `.txt` prompt file (click **Use Built-in Part Prompt** to restore). The selected **Coding Part** still determines which CSV columns are checked and backfilled. *(Tip: Write explicit inclusion/exclusion rules, test on 1–2 articles in `SingleCoder` first, and if you polish your prompt with another AI, verify that its definitions still match your codebook.)*
   * **Custom Coding Schema (`.json` / `.yaml`, Optional)**: Click **Load Coding Schema (.json / .yaml)** to load a reusable config file that binds your own `prompt.txt` and maps JSON output keys directly to any CSV column letters (e.g., `P`, `Q`, `AK`). Click **Use Built-in Part 1–4** to switch back.
   * **Model**: Leave the recommended default (`gemma-4-31b-it` or `gemini-3.5-flash-lite`) for Cloud, or click **Detect Local Models** / enter your Ollama model name (e.g., `llama3.1:8b`) for Local LLM.
   * **Start Row**: Leave as `0` to process all remaining un-coded rows.
4. **Credentials / Server**: For Gemini Cloud, paste API Key 1 (and optionally Key 2). For Local LLM, verify your local server URL (default `http://localhost:11434`).
5. Click **Start Batch Analysis**. *(Tip: Use the moon/sun icon in the top-right corner of any desktop app to switch between Light and Dark mode.)*

#### Auto-Generate a `.json` / `.yaml` Schema with AI (No Manual Coding Needed)
If you want to use your own spreadsheet columns without writing JSON or YAML by hand, paste the following prompt into ChatGPT, Gemini, or Claude along with your `prompt.txt` and column letters (full API spec in [BATCH_SCHEMA.md](./BATCH_SCHEMA.md)):

```text
Generate a valid JSON schema file for MMIWG BatchCoder based on my prompt and spreadsheet columns below.
Rules:
- Top-level fields: "name", "model" (default "gemma-4-31b-it"), "presence_column" (default "E", or null if not needed), "skip_if_filled_column" (first target column letter), "prompt_file" (e.g. "./my_prompt.txt"), and "mappings".
- "mappings" must map each exact JSON key from my prompt (use dot-notation like "suspect_info.perpetrators_count" for nested keys) to {"column": "<LETTER>", "type": "int|str|float|bool", "default": <0 or "">}.
- Output ONLY valid JSON.

My prompt.txt file path: ./my_prompt.txt
My JSON keys and target Google Sheet columns:
[Paste your prompt's JSON output example and list which column letter each variable should fill, e.g., mmiwg_mentioned -> P, ...]
```

![Batch Coder interface showing input/output CSV selectors, Part dropdown, dual API key inputs, and live coding log](./batch_coder_ui.png)

---

### App 4: Single-Article Desktop Coder (`SingleCoder`)

**Purpose**: Ideal for testing prompts, pilot coding, or fast-track coding of individual articles with **built-in verbatim evidence cross-referencing**—all inside a standalone `.exe` / `.app` without spinning up a browser, using either **Gemini Cloud API** or a **Local LLM (`Ollama / llama.cpp`)**.

* **Include Verbatim Evidence for Cross-Referencing (Enabled by default)**: Instructs the model to return the exact supporting sentence from the article alongside every coded variable (`Part 1`–`Part 4`). Also supports **`Articles (A-N)`** for single-article relevance screening and bibliographic extraction.
* **Custom Prompt Support (`.txt`)**: Optionally click **Load Custom Prompt (.txt)** to test your own external prompt file, or click **Use Built-in Part Prompt** to switch back to the canonical Part 1–4 codebook.
* **Cross-Reference Evidence Verification Table**: Automatically checks whether each quoted sentence appears verbatim in the source article text (`Verified in text` vs. `Quote check / paraphrased`), allowing researchers to double-check AI decisions immediately.
* **Copy / Save JSON**: Copy the structured JSON output to the clipboard or save it directly as `coding_output.json`.

#### Step-by-Step
1. Launch **SingleCoder**.
2. Choose your **LLM Backend** (`Gemini Cloud API` or `Local LLM (Ollama / llama.cpp)`), select your **Coding Part** (`Part 1`–`Part 4` or `Articles (A-N)`), and pick your **Model** (or click **Detect Local Models** for Ollama/`llama.cpp`). Keep **Include Verbatim Evidence for Cross-Referencing** checked (or load an external `.txt` prompt via **Load Custom Prompt (.txt)**).
3. For Gemini Cloud, paste your Gemini API key (and optionally Key 2 for dual-key alternation). For Local LLM, verify your local server URL (default `http://localhost:11434`).
4. Provide the article content:
   * Click **Upload/Select Local PDF File** to extract text directly from a PDF, **or**
   * Paste the article text directly into the text box.
5. Click **Start Analysis**.
6. Review the **Cross-Reference Evidence Verification** table and structured JSON output below, then click **Copy JSON** or **Save JSON** (or **Show Raw Output Log** to inspect the full model response).

![Single-Article Desktop Coder interface with PDF upload button, prompt part selector, and formatted JSON output](./single_coder_desktop_ui.png)

---

### App 5: Semantic Highlighter Desktop (`Highlighter`)

**Purpose**: Assists **Manual Screening** by highlighting named entities (e.g., `PERSON`, `GPE`, `ORG`) directly inside PDFs and extracting NewsBank header metadata—packaged as a standalone `.exe` / `.app` with **no Python installation required**.

#### On-Demand Model Download & Storage Location
To keep the installer small and avoid bundling multi-gigabyte PyTorch weights:
* **Choose Your Model Size**:
  * `en_core_web_sm` (~12 MB) — Fastest download and processing.
  * `en_core_web_md` (~40 MB) — Balanced accuracy and word vectors.
  * `en_core_web_lg` (~560 MB) — Highest non-transformer accuracy.
* **Safe Default Storage (`Documents/MMIWG_Models`)**: Downloaded models are stored in your user `Documents/MMIWG_Models` folder (never inside `/Applications` or read-only program folders). You can click **Change Folder** at any time to choose a custom directory; your preference is saved automatically.

#### Step-by-Step
1. Launch **Highlighter**.
2. Select a spaCy model (`sm`, `md`, or `lg`) and click **Download & Load Model** (only needs to be downloaded once; subsequent launches just click **Load Model**).
3. Configure your **Custom Entity Highlighting Rules** (defaults: `GPE` in cyan `(0, 1, 1)` and `PERSON` in red `(1, 0, 0)`).
4. Click **Select PDF**, then **Run NER Highlighting**.
5. Review or edit the extracted **NewsBank Metadata** (click **Copy Metadata (TSV)** to paste directly into Google Sheets/Excel), inspect the page-by-page preview, and click **Save Highlighted PDF** or **Open in Default PDF Viewer**.

![Semantic Highlighter Desktop interface showing on-demand spaCy model setup, NER rules, 11-column metadata, and PDF preview](./highlighter_desktop_ui.png)

---

### App 6: Semantic Highlighter Web (`apps/reader_web` — `en_core_web_trf`)

The web highlighter runs locally inside your web browser (Chrome, Edge, Safari, Firefox) and is retained for researchers who specifically need the **transformer model (`en_core_web_trf`)**. *(Single-article coding with verbatim evidence verification is now built directly into **SingleCoder**).*

> [!IMPORTANT]
> **Full Repository Required**: Unlike the five standalone desktop apps above, `apps/reader_web` is **not** distributed as a single `.exe` / `.app`. Before running the setup scripts below, download the repository ZIP from GitHub (**Code → Download ZIP**) or run `git clone`, and ensure **Python 3** is installed on your computer.

#### Zero-Command One-Click Setup
You do not need to install packages or download AI models in the terminal:
* **macOS**: Double-click `apps/reader_web/scripts/install_mac.command`.
* **Windows**: Double-click `apps/reader_web/scripts/install_win.bat`.
*(The installer automatically creates the isolated environment, installs all requirements, and downloads the required spaCy model).*

#### 1. Semantic Enhancement Reader (`semantic_highlighter.py`)
**Launch**: Double-click `apps/reader_web/scripts/run_highlighter_mac.command` (macOS) or `apps/reader_web/scripts/run_highlighter_win.bat` (Windows).

* **Custom Entity Highlighting Rules**:
  Enter any standard Named Entity Recognition (NER) tag and its RGB color `(Red, Green, Blue)` between `0` and `1`:
  * `(1, 0, 0)` = Red
  * `(0, 1, 0)` = Green
  * `(0, 0, 1)` = Blue
  * `(0, 1, 1)` = Cyan
  * `(1, 0.65, 0)` = Orange

> [!TIP]
> **Standard NER Tags Reference**: The highlighter uses spaCy's transformer model (`en_core_web_trf`). For the official list of supported entities, see the **[spaCy OntoNotes 5 Named Entity Recognition Specification](https://spacy.io/models/en#en_core_web_trf)**:
> * `PERSON`: People, including fictional characters.
> * `GPE`: Countries, cities, states, tribal reservations.
> * `ORG`: Companies, government agencies, tribal councils, institutions.
> * `DATE`: Absolute or relative dates or periods.
> * `LAW`: Named documents made into laws (e.g., "Savanna's Act", "Senate Resolution 60").
> * `NORP`: Nationalities, religious or political groups (e.g., "Native American", "Navajo").

* **Automatic NewsBank Metadata Extraction**: The app parses the article's header line using date-anchor regex and places the metadata (Author, Publisher, Publication Date, Year) into an **editable spreadsheet** at the top of the page.
* **Inline PDF Preview & Download**: Preview the highlighted PDF in your browser and click **Download Highlighted PDF** to save.

![Semantic Enhancement Reader interface showing sidebar NER rules, editable metadata table, and highlighted PDF preview](./semantic_highlighter_ui.png)

---

## 4. Summary of One-Click Launcher Scripts

To make things easy for anyone on your team, the web highlighter scripts are located in `apps/reader_web/scripts/`:

| Platform | Action | Script to Double-Click |
| :--- | :--- | :--- |
| **macOS** | First-time Setup | `apps/reader_web/scripts/install_mac.command` |
| **macOS** | Launch Semantic Highlighter | `apps/reader_web/scripts/run_highlighter_mac.command` |
| **Windows** | First-time Setup | `apps/reader_web/scripts/install_win.bat` |
| **Windows** | Launch Semantic Highlighter | `apps/reader_web/scripts/run_highlighter_win.bat` |

*(Note: On macOS, remember to grant initial file permission once by double-clicking or right-clicking if prompted).*

---

## 5. Frequently Asked Questions (FAQ)

**Q: Do I need to re-download the spaCy model every time?**  
A: No. For **Highlighter (Desktop)**, the selected `sm`/`md`/`lg` model is downloaded once into `Documents/MMIWG_Models` (or your custom folder) and reused on future launches via **Load Model**. For **Semantic Highlighter Web**, `install_mac.command` / `install_win.bat` downloads `en_core_web_trf` once into `.venv`.

**Q: Why was an article skipped during Batch Coding?**  
A: `BatchCoder` only processes rows where Column `E` is **non-empty** and the target coding column is **empty**. If Column `E` is blank, or if the target column already has a value (from an earlier run or a skip placeholder), the row is skipped. Clear the target column in your CSV if you want to re-code it.

**Q: Can I use `BatchCoder` with subfolders?**  
A: Yes! `BatchCoder` recursively searches all subdirectories inside your selected source folder. As long as the filename begins with `0008`, `001`, `002`, etc., it will locate it regardless of folder depth.

**Q: Can I run `BatchCoder` or `SingleCoder` completely offline without a Gemini API key?**  
A: Yes! Install [Ollama](https://ollama.com/) (or run `llama.cpp` / LM Studio locally), switch **LLM Backend** to **Local LLM (Ollama / llama.cpp)**, and click **Detect Local Models**. No internet connection or Gemini API key is required.

**Q: What if macOS asks for permission to access Desktop, Documents, or Downloads?**  
A: Click **Allow** when prompted so the app can read your selected PDFs and save CSVs. If you previously clicked Don't Allow, open **System Settings → Privacy & Security → Files and Folders**, expand the app (`BatchCoder`, `SingleCoder`, `OCRProcessor`, `DriveDownloader`, or `Highlighter`), and toggle folder access on.
