import multiprocessing
import sys
from pathlib import Path

if __name__ == "__main__":
    multiprocessing.freeze_support()

if not getattr(sys, "frozen", False):
    _REPO_ROOT = str(Path(__file__).resolve().parents[2])
    if _REPO_ROOT not in sys.path:
        sys.path.insert(0, _REPO_ROOT)

import json
import os
import re
import threading
import pymupdf as fitz  # PyMuPDF
import flet as ft

from core.llm_client import (
    BACKEND_CLOUD,
    BACKEND_LOCAL,
    DEFAULT_LOCAL_URL,
    extract_last_json_object,
    fetch_local_models,
    generate_coding_response,
)
from core.macos_runtime import prepare_macos_runtime
from core.pdf_utils import clean_path, read_source_file_content
from core.prompts import ARTICLES_INGEST_PROMPT, BATCH_PROMPTS, PART_DESCRIPTIONS, WEB_PROMPTS

MODEL_OPTIONS_PER_PART = {
    "Articles (A-N)": ["gemini-3.5-flash-lite", "gemma-4-31b-it", "gemini-3.1-flash-lite", "gemma-4-26b-it"],
    "Part 1": ["gemma-4-31b-it", "gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemma-4-26b-it"],
    "Part 2": ["gemma-4-31b-it", "gemini-3.1-flash-lite", "gemini-3.5-flash-lite"],
    "Part 3": ["gemma-4-31b-it", "gemini-3.1-flash-lite", "gemini-3.5-flash-lite"],
    "Part 4": ["gemini-3.5-flash-lite", "gemma-4-31b-it", "gemini-3.1-flash-lite"],
}

DEFAULT_MODEL_PER_PART = {
    "Articles (A-N)": "gemini-3.5-flash-lite",
    "Part 1": "gemma-4-31b-it",
    "Part 2": "gemma-4-31b-it",
    "Part 3": "gemma-4-31b-it",
    "Part 4": "gemini-3.5-flash-lite",
}

key_toggle_counter = 0


def clean_and_parse_output(raw_text):
    """Extract the JSON block from raw LLM output."""
    if not raw_text:
        return ""
    try:
        obj = extract_last_json_object(raw_text)
        if obj is not None:
            return json.dumps(obj, indent=2, ensure_ascii=False)
        clean_text = re.sub(r"```json\s*|\s*```", "", raw_text).strip()
        start_idx = clean_text.find("{")
        end_idx = clean_text.rfind("}")
        if start_idx != -1 and end_idx != -1 and end_idx >= start_idx:
            return clean_text[start_idx : end_idx + 1]
        return clean_text
    except Exception:
        return raw_text


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip().lower()


def extract_evidence_rows(parsed_json: dict, source_text: str) -> list:
    """Build cross-reference verification rows from Part 1-4 JSON output."""
    if not isinstance(parsed_json, dict):
        return []

    norm_source = _normalize_ws(source_text)
    rows = []

    def check_quote(quote: str):
        q = str(quote or "").strip()
        if not q:
            return "—", ft.Colors.GREY_600
        if _normalize_ws(q) in norm_source:
            return "Verified in text", ft.Colors.GREEN_700
        return "Quote check / paraphrased", ft.Colors.ORANGE_700

    # Handle Part 4 structure (victims list + suspect_info + counts)
    if "victims" in parsed_json or "suspect_info" in parsed_json:
        for idx, victim in enumerate(parsed_json.get("victims", []), start=1):
            if not isinstance(victim, dict):
                continue
            label = f"Victim #{idx} ({victim.get('name', 'Unknown')})"
            val = f"{victim.get('status', 'unknown')} | {victim.get('gender', 'unknown')} | {victim.get('race', 'Unknown')}"
            ev = str(victim.get("evidence", "") or "").strip()
            status, color = check_quote(ev)
            rows.append({"variable": label, "value": val, "evidence": ev, "status": status, "color": color})

        suspect = parsed_json.get("suspect_info")
        if isinstance(suspect, dict):
            ev = str(suspect.get("evidence", "") or "").strip()
            status, color = check_quote(ev)
            val = f"count={suspect.get('perpetrators_count', 0)}, race={suspect.get('perpetrators_race', '') or 'N/A'}"
            rows.append({"variable": "suspect_info", "value": val, "evidence": ev, "status": status, "color": color})
        return rows

    # Handle Part 1, Part 2, Part 3 structures
    for key, item in parsed_json.items():
        if isinstance(item, dict):
            val = item.get("value", item.get("count", ""))
            ev = str(item.get("evidence", "") or "").strip()
            status, color = check_quote(ev)
            rows.append({"variable": key, "value": str(val), "evidence": ev, "status": status, "color": color})
        else:
            rows.append({"variable": key, "value": str(item), "evidence": "", "status": "—", "color": ft.Colors.GREY_600})

    return rows


def run_single_document_analysis(
    text,
    selected_prompt,
    model_name,
    api_key_1,
    api_key_2,
    backend=BACKEND_CLOUD,
    local_url=DEFAULT_LOCAL_URL,
):
    """Execute single-document coding via Gemini Cloud API or Local LLM."""
    global key_toggle_counter
    prompt = f"{selected_prompt}\n\nArticle Text:\n{text}"

    if backend == BACKEND_LOCAL:
        current_api_key = ""
        key_label = f"Local LLM ({model_name})"
    elif not api_key_2 or not api_key_2.strip():
        current_api_key = api_key_1.strip()
        key_label = "Key 1 (Single)"
    else:
        if key_toggle_counter % 2 == 0:
            current_api_key = api_key_1.strip()
            key_label = "Key 1 (Dual Alternate)"
        else:
            current_api_key = api_key_2.strip()
            key_label = "Key 2 (Dual Alternate)"
        key_toggle_counter += 1

    try:
        res_text = generate_coding_response(
            prompt=prompt,
            model_name=model_name,
            backend=backend,
            api_key=current_api_key,
            local_base_url=local_url,
        )
        return res_text, key_label, None
    except Exception as e:
        return None, key_label, str(e)


def main(page: ft.Page):
    page.title = "MMIWG Single-Article Quantitative Coder (Desktop)"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 20
    page.scroll = ft.ScrollMode.AUTO
    page.window.width = 1040
    page.window.height = 860

    state = {
        "custom_prompt": None,
        "custom_prompt_name": None,
    }

    # --- UI Controls ---
    backend_dropdown = ft.Dropdown(
        label="LLM Backend:",
        options=[ft.dropdown.Option(BACKEND_CLOUD), ft.dropdown.Option(BACKEND_LOCAL)],
        value=BACKEND_CLOUD,
        width=260,
    )

    SINGLE_CODER_PARTS = [*BATCH_PROMPTS.keys(), "Articles (A-N)"]

    task_dropdown = ft.Dropdown(
        label="Select Coding Part:",
        options=[ft.dropdown.Option(key=k, text=PART_DESCRIPTIONS.get(k, k)) for k in SINGLE_CODER_PARTS],
        value="Part 1",
        width=480,
    )

    model_dropdown = ft.Dropdown(
        label="Select Model:",
        options=[ft.dropdown.Option(m) for m in MODEL_OPTIONS_PER_PART["Part 1"]],
        value=DEFAULT_MODEL_PER_PART["Part 1"],
        width=240,
    )

    evidence_checkbox = ft.Checkbox(
        label="Include Verbatim Evidence for Cross-Referencing",
        value=True,
    )

    api_key_1_input = ft.TextField(
        label="API Key 1 (Primary):",
        password=True,
        can_reveal_password=True,
        hint_text="Required Google AI Studio API Key",
        width=380,
    )

    api_key_2_input = ft.TextField(
        label="API Key 2 (Backup / Optional):",
        password=True,
        can_reveal_password=True,
        hint_text="Optional: Alternate requests to bypass quota limits",
        width=380,
    )

    local_url_input = ft.TextField(
        label="Local Server URL (Ollama / llama.cpp):",
        value=DEFAULT_LOCAL_URL,
        hint_text="e.g. http://localhost:11434 or http://localhost:8080",
        width=300,
    )
    local_model_input = ft.TextField(
        label="Local Model Name:",
        value="llama3.1:8b",
        hint_text="e.g. llama3.1:8b, qwen2.5:14b",
        width=240,
    )
    local_detected_dropdown = ft.Dropdown(
        label="Detected Local Models:",
        options=[],
        width=220,
        visible=False,
    )

    def on_local_detected_select(e):
        if local_detected_dropdown.value:
            local_model_input.value = local_detected_dropdown.value
            page.update()

    local_detected_dropdown.on_select = on_local_detected_select

    def on_detect_local_models(e):
        url = (local_url_input.value or DEFAULT_LOCAL_URL).strip()
        try:
            models = fetch_local_models(url)
            if models:
                local_detected_dropdown.options = [ft.dropdown.Option(m) for m in models]
                local_detected_dropdown.value = models[0]
                local_detected_dropdown.visible = True
                local_model_input.value = models[0]
                status_text.value = f"Detected {len(models)} local model(s) at {url}."
                status_text.color = ft.Colors.GREEN_700
            else:
                local_detected_dropdown.visible = False
                status_text.value = f"Connected to {url}, but no models were returned."
                status_text.color = ft.Colors.ORANGE_700
        except Exception as ex:
            local_detected_dropdown.visible = False
            status_text.value = str(ex)
            status_text.color = ft.Colors.RED_700
        page.update()

    detect_local_btn = ft.OutlinedButton(
        content="Detect Models",
        icon=ft.Icons.REFRESH,
        on_click=on_detect_local_models,
    )

    article_text_input = ft.TextField(
        label="Article Content (Paste text or pick a PDF file):",
        multiline=True,
        min_lines=10,
        max_lines=18,
        hint_text="Enter or paste article text here...",
    )

    status_text = ft.Text("", size=14, weight=ft.FontWeight.BOLD, color=ft.Colors.BLUE_700)
    progress_ring = ft.ProgressRing(visible=False, width=24, height=24)

    # Cross-reference evidence verification table
    evidence_table = ft.DataTable(
        columns=[
            ft.DataColumn(ft.Text("Variable", weight=ft.FontWeight.BOLD)),
            ft.DataColumn(ft.Text("Coded Value", weight=ft.FontWeight.BOLD)),
            ft.DataColumn(ft.Text("Cross-Ref Status", weight=ft.FontWeight.BOLD)),
            ft.DataColumn(ft.Text("Verbatim Evidence Quote", weight=ft.FontWeight.BOLD)),
        ],
        rows=[],
        column_spacing=20,
        data_row_min_height=40,
        data_row_max_height=140,
        heading_row_color=ft.Colors.SURFACE_CONTAINER_HIGH,
    )

    evidence_card = ft.Card(
        visible=False,
        content=ft.Container(
            padding=15,
            content=ft.Column(
                [
                    ft.Text(
                        "Cross-Reference Evidence Verification",
                        size=16,
                        weight=ft.FontWeight.BOLD,
                    ),
                    ft.Text(
                        "Automatically checks each returned verbatim quote against the source article text.",
                        size=12,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                    ),
                    ft.Row([evidence_table], scroll=ft.ScrollMode.AUTO),
                ],
                spacing=8,
            ),
        ),
    )

    output_code_field = ft.TextField(
        label="Structured JSON Result:",
        multiline=True,
        read_only=True,
        min_lines=8,
        max_lines=15,
        value="",
    )

    raw_log_field = ft.TextField(
        label="Raw Model Output Log:",
        multiline=True,
        read_only=True,
        min_lines=4,
        max_lines=10,
        value="",
        visible=False,
    )

    def populate_evidence_table(clean_json: str, source_text: str):
        evidence_table.rows.clear()
        try:
            parsed = json.loads(clean_json)
            rows = extract_evidence_rows(parsed, source_text)
            for r in rows:
                evidence_table.rows.append(
                    ft.DataRow(
                        cells=[
                            ft.DataCell(ft.Text(r["variable"], size=12, weight=ft.FontWeight.W_500)),
                            ft.DataCell(ft.Text(r["value"], size=12)),
                            ft.DataCell(ft.Text(r["status"], size=12, color=r["color"], weight=ft.FontWeight.W_500)),
                            ft.DataCell(
                                ft.Container(
                                    width=460,
                                    content=ft.Text(r["evidence"] or "—", size=12, selectable=True),
                                )
                            ),
                        ]
                    )
                )
            evidence_card.visible = len(rows) > 0
        except Exception:
            evidence_card.visible = False

    toggle_log_btn = ft.Button(content="Show Raw Output Log", icon=ft.Icons.SUBTITLES)

    def on_toggle_raw_log(e):
        raw_log_field.visible = not raw_log_field.visible
        toggle_log_btn.content = "Hide Raw Output Log" if raw_log_field.visible else "Show Raw Output Log"
        page.update()

    toggle_log_btn.on_click = on_toggle_raw_log

    async def on_copy_json(e):
        if output_code_field.value:
            await ft.Clipboard().set(output_code_field.value)
            status_text.value = "Structured JSON copied to clipboard."
            status_text.color = ft.Colors.GREEN_700
            page.update()

    copy_json_btn = ft.OutlinedButton(content="Copy JSON", icon=ft.Icons.COPY, on_click=on_copy_json)

    save_json_picker = ft.FilePicker()

    async def on_save_json(e):
        if not output_code_field.value:
            return
        try:
            save_path = await save_json_picker.save_file(
                dialog_title="Save Coding Output JSON",
                file_name="coding_output.json",
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["json"],
                src_bytes=output_code_field.value.encode("utf-8"),
            )
            if save_path:
                target_path = clean_path(save_path)
                with open(target_path, "w", encoding="utf-8") as f:
                    f.write(output_code_field.value)
                status_text.value = f"Saved JSON results to: {target_path}"
                status_text.color = ft.Colors.GREEN_700
                page.update()
        except Exception as err:
            status_text.value = f"File dialog error: {err}"
            status_text.color = ft.Colors.RED_700
            page.update()

    save_json_btn = ft.OutlinedButton(
        content="Save JSON",
        icon=ft.Icons.SAVE,
        on_click=on_save_json,
    )

    def on_task_changed(e):
        part = task_dropdown.value
        allowed_models = MODEL_OPTIONS_PER_PART.get(part, [])
        model_dropdown.options = [ft.dropdown.Option(m) for m in allowed_models]
        model_dropdown.value = DEFAULT_MODEL_PER_PART.get(part, allowed_models[0] if allowed_models else "")
        if state["custom_prompt"] is None:
            evidence_checkbox.disabled = part == "Articles (A-N)"
        page.update()

    task_dropdown.on_select = on_task_changed

    # --- FilePicker (PDF Extraction) ---
    file_picker = ft.FilePicker()

    async def on_pick_pdf(e):
        try:
            files = await file_picker.pick_files(allow_multiple=False, allowed_extensions=["pdf"])
            if files and len(files) > 0 and files[0].path:
                picked_path = clean_path(files[0].path)
                if picked_path and picked_path.lower().endswith(".pdf"):
                    try:
                        blocks_text = []
                        with fitz.open(picked_path) as doc:
                            for p in doc:
                                for b in p.get_text("blocks"):
                                    if b[4].strip():
                                        blocks_text.append(b[4].strip())
                        extracted_text = "\n\n".join(blocks_text)
                        if extracted_text.strip():
                            article_text_input.value = extracted_text
                            status_text.value = f"Loaded PDF text: {os.path.basename(picked_path)}"
                            status_text.color = ft.Colors.GREEN_700
                        else:
                            status_text.value = f"Warning: No readable text found in PDF: {os.path.basename(picked_path)}"
                            status_text.color = ft.Colors.ORANGE_700
                    except Exception as err:
                        status_text.value = f"Failed to read PDF: {err}"
                        status_text.color = ft.Colors.RED_700
                    page.update()
        except Exception as err:
            status_text.value = f"File dialog error: {err}"
            status_text.color = ft.Colors.RED_700
            page.update()

    btn_pick_pdf = ft.Button(
        content="Upload/Select Local PDF File",
        icon=ft.Icons.PICTURE_AS_PDF,
        on_click=on_pick_pdf,
    )

    prompt_picker = ft.FilePicker()
    prompt_status_text = ft.Text(
        "Prompt Source: Built-in Part 1–4 Codebook",
        size=12,
        color=ft.Colors.ON_SURFACE_VARIANT,
    )

    def on_clear_prompt(e):
        state["custom_prompt"] = None
        state["custom_prompt_name"] = None
        prompt_status_text.value = "Prompt Source: Built-in Part 1–4 Codebook"
        prompt_status_text.color = ft.Colors.ON_SURFACE_VARIANT
        clear_prompt_btn.visible = False
        evidence_checkbox.disabled = task_dropdown.value == "Articles (A-N)"
        page.update()

    clear_prompt_btn = ft.TextButton(
        content="Use Built-in Part Prompt",
        icon=ft.Icons.RESTORE,
        visible=False,
        on_click=on_clear_prompt,
    )

    async def on_load_prompt(e):
        try:
            files = await prompt_picker.pick_files(
                dialog_title="Select Custom Prompt (.txt)",
                allow_multiple=False,
                allowed_extensions=["txt"],
            )
            if files and files[0].path:
                picked = clean_path(files[0].path)
                try:
                    content = read_source_file_content(picked).strip()
                except Exception as err:
                    status_text.value = f"Failed to read prompt file: {err}"
                    status_text.color = ft.Colors.RED_700
                    page.update()
                    return
                if not content:
                    status_text.value = "Error: Selected prompt .txt file is empty."
                    status_text.color = ft.Colors.RED_700
                    page.update()
                    return
                state["custom_prompt"] = content
                state["custom_prompt_name"] = os.path.basename(picked)
                prompt_status_text.value = f"Prompt Source: Custom ({state['custom_prompt_name']}, {len(content)} chars)"
                prompt_status_text.color = ft.Colors.BLUE_700
                clear_prompt_btn.visible = True
                evidence_checkbox.disabled = True
                page.update()
        except Exception as err:
            status_text.value = f"File dialog error: {err}"
            status_text.color = ft.Colors.RED_700
            page.update()

    load_prompt_btn = ft.OutlinedButton(
        content="Load Custom Prompt (.txt)",
        icon=ft.Icons.UPLOAD_FILE,
        on_click=on_load_prompt,
    )

    def on_start_analysis(e):
        key1 = api_key_1_input.value or ""
        key2 = api_key_2_input.value or ""
        text = article_text_input.value or ""
        part = task_dropdown.value
        backend = backend_dropdown.value or BACKEND_CLOUD
        local_url = (local_url_input.value or DEFAULT_LOCAL_URL).strip()
        selected_model = (
            (local_model_input.value or "").strip()
            if backend == BACKEND_LOCAL
            else model_dropdown.value
        )
        include_evidence = bool(evidence_checkbox.value)
        custom_prompt = state["custom_prompt"]
        custom_prompt_name = state["custom_prompt_name"]

        if backend == BACKEND_CLOUD and not key1.strip():
            status_text.value = "Error: Please provide API Key 1 in the configuration panel."
            status_text.color = ft.Colors.RED_700
            page.update()
            return

        if backend == BACKEND_LOCAL and not selected_model:
            status_text.value = "Error: Please enter or detect a Local Model Name."
            status_text.color = ft.Colors.RED_700
            page.update()
            return

        if not text.strip():
            status_text.value = "Error: Article text is empty. Please paste text or select a PDF file."
            status_text.color = ft.Colors.RED_700
            page.update()
            return

        btn_run.disabled = True
        if custom_prompt:
            status_text.value = f"Analyzing using [{selected_model}] with custom prompt [{custom_prompt_name}]..."
            active_prompt = custom_prompt
        elif part == "Articles (A-N)":
            status_text.value = f"Analyzing using [{selected_model}] on [Articles (A-N)]..."
            active_prompt = ARTICLES_INGEST_PROMPT
        else:
            status_text.value = f"Analyzing using [{selected_model}] on [{part}]..."
            prompt_map = WEB_PROMPTS if include_evidence else BATCH_PROMPTS
            active_prompt = prompt_map.get(part, BATCH_PROMPTS[part])
        status_text.color = ft.Colors.BLUE_700
        progress_ring.visible = True
        page.update()

        def worker():
            try:
                raw_res, channel, err = run_single_document_analysis(
                    text,
                    active_prompt,
                    selected_model,
                    key1,
                    key2,
                    backend=backend,
                    local_url=local_url,
                )
                if err:
                    status_text.value = f"API Error via [{channel}]: {err}"
                    status_text.color = ft.Colors.RED_700
                    evidence_card.visible = False
                else:
                    status_text.value = f"Analysis Complete! (Channel: {channel})"
                    status_text.color = ft.Colors.GREEN_700
                    clean_json = clean_and_parse_output(raw_res)
                    output_code_field.value = clean_json
                    raw_log_field.value = raw_res or ""
                    populate_evidence_table(clean_json, text)
            finally:
                progress_ring.visible = False
                btn_run.disabled = False
                page.update()

        page.run_thread(worker)

    btn_run = ft.Button(
        content="Start Analysis",
        icon=ft.Icons.PLAY_ARROW,
        on_click=on_start_analysis,
        bgcolor=ft.Colors.BLUE_700,
        color=ft.Colors.WHITE,
    )

    config_row = ft.Row(
        [backend_dropdown, task_dropdown, model_dropdown, btn_pick_pdf, evidence_checkbox],
        alignment=ft.MainAxisAlignment.START,
        spacing=12,
        wrap=True,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    prompt_row = ft.Row(
        [load_prompt_btn, clear_prompt_btn, prompt_status_text],
        alignment=ft.MainAxisAlignment.START,
        spacing=12,
        wrap=True,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    keys_row = ft.Row(
        [api_key_1_input, api_key_2_input],
        alignment=ft.MainAxisAlignment.START,
        spacing=12,
        wrap=True,
        visible=True,
    )
    local_row = ft.Row(
        [local_url_input, local_model_input, detect_local_btn, local_detected_dropdown],
        alignment=ft.MainAxisAlignment.START,
        spacing=12,
        wrap=True,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        visible=False,
    )

    def on_backend_changed(e):
        is_local = backend_dropdown.value == BACKEND_LOCAL
        keys_row.visible = not is_local
        local_row.visible = is_local
        model_dropdown.visible = not is_local
        page.update()

    backend_dropdown.on_select = on_backend_changed
    action_row = ft.Row(
        [btn_run, progress_ring, status_text],
        alignment=ft.MainAxisAlignment.START,
        spacing=12,
        wrap=True,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

    def toggle_theme(e):
        is_dark = page.theme_mode == ft.ThemeMode.DARK
        page.theme_mode = ft.ThemeMode.LIGHT if is_dark else ft.ThemeMode.DARK
        theme_btn.icon = ft.Icons.DARK_MODE if is_dark else ft.Icons.LIGHT_MODE
        theme_btn.tooltip = "Switch to Dark Mode" if is_dark else "Switch to Light Mode"
        page.update()

    theme_btn = ft.IconButton(
        icon=ft.Icons.DARK_MODE,
        tooltip="Switch to Dark Mode",
        on_click=toggle_theme,
    )

    page.add(
        ft.Row(
            [
                ft.Text("One-Touch News Text Quantitative Coding Tool", size=22, weight=ft.FontWeight.BOLD),
                theme_btn,
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        ft.Text(
            "Fast-track single-article coding with verbatim evidence cross-referencing.",
            size=13,
            color=ft.Colors.ON_SURFACE_VARIANT,
        ),
        ft.Card(
            content=ft.Container(
                padding=15,
                content=ft.Column(
                    [
                        ft.Text("1. Coding Configuration & API Keys", size=15, weight=ft.FontWeight.BOLD),
                        config_row,
                        prompt_row,
                        keys_row,
                        local_row,
                    ],
                    spacing=10,
                ),
            )
        ),
        ft.Card(
            content=ft.Container(
                padding=15,
                content=ft.Column(
                    [
                        ft.Text("2. Article Content & Execution", size=15, weight=ft.FontWeight.BOLD),
                        article_text_input,
                        action_row,
                    ],
                    spacing=10,
                ),
            )
        ),
        evidence_card,
        ft.Card(
            content=ft.Container(
                padding=15,
                content=ft.Column(
                    [
                        ft.Text("3. Structured JSON Output & Raw Log", size=15, weight=ft.FontWeight.BOLD),
                        output_code_field,
                        ft.Row([copy_json_btn, save_json_btn, toggle_log_btn], wrap=True),
                        raw_log_field,
                    ],
                    spacing=10,
                ),
            )
        ),
    )


if __name__ == "__main__":
    prepare_macos_runtime()
    ft.run(main)
