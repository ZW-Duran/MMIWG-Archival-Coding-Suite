"""Custom JSON/YAML coding schema loader and CSV backfill helpers for BatchCoder."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import yaml

from core.pdf_utils import clean_path


def col_to_index(col_spec: str | int) -> int:
    """Convert an Excel/Sheets column letter (e.g. 'P', 'AD') or 0-based int to a 0-based index."""
    if isinstance(col_spec, int):
        if col_spec < 0:
            raise ValueError(f"Column index must be >= 0, got {col_spec}")
        return col_spec

    col_str = str(col_spec).strip().upper()
    if not col_str:
        raise ValueError("Column letter cannot be empty")
    if col_str.isdigit():
        idx = int(col_str)
        if idx < 0:
            raise ValueError(f"Column index must be >= 0, got {idx}")
        return idx

    idx = 0
    for char in col_str:
        if not ("A" <= char <= "Z"):
            raise ValueError(f"Invalid column letter: {col_spec!r}")
        idx = idx * 26 + (ord(char) - ord("A") + 1)
    return idx - 1


def _normalize_mappings(raw_mappings: Any) -> list[dict[str, Any]]:
    """Normalize dict or list mappings into a list of {key, column, col_idx, type, default}."""
    entries: list[dict[str, Any]] = []

    if isinstance(raw_mappings, dict):
        items = list(raw_mappings.items())
    elif isinstance(raw_mappings, list):
        items = []
        for item in raw_mappings:
            if not isinstance(item, dict) or "key" not in item:
                raise ValueError("List-style 'mappings' entries must be objects with 'key' and 'column'.")
            items.append((item["key"], item))
    else:
        raise ValueError("'mappings' must be a JSON/YAML object or list of mapping objects.")

    for json_key, spec in items:
        key_str = str(json_key).strip()
        if not key_str:
            raise ValueError("Mapping key cannot be empty.")

        if isinstance(spec, (str, int)):
            col_ref = spec
            val_type = "auto"
            default_val: Any = ""
        elif isinstance(spec, dict):
            if "column" not in spec:
                raise ValueError(f"Mapping '{key_str}' is missing required 'column' field.")
            col_ref = spec["column"]
            val_type = str(spec.get("type", "auto")).strip().lower()
            if val_type not in ("auto", "int", "float", "str", "bool"):
                raise ValueError(f"Unsupported type '{val_type}' for '{key_str}'. Use auto/int/float/str/bool.")
            default_val = spec.get("default", 0 if val_type == "int" else "")
        else:
            raise ValueError(f"Invalid mapping spec for '{key_str}': {spec!r}")

        col_idx = col_to_index(col_ref)
        entries.append(
            {
                "key": key_str,
                "column": str(col_ref).upper(),
                "col_idx": col_idx,
                "type": val_type,
                "default": default_val,
            }
        )

    if not entries:
        raise ValueError("'mappings' cannot be empty.")
    return entries


def load_coding_schema(schema_path: str) -> dict[str, Any]:
    """Load and validate a .json, .yaml, or .yml batch coding schema file."""
    path = Path(clean_path(schema_path))
    if not path.is_file():
        raise FileNotFoundError(f"Schema file not found: {schema_path}")

    try:
        raw_text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raw_text = path.read_text(encoding="utf-8-sig", errors="replace")

    ext = path.suffix.lower()
    if ext == ".json":
        data = json.loads(raw_text)
    elif ext in (".yaml", ".yml"):
        data = yaml.safe_load(raw_text)
    else:
        raise ValueError(f"Unsupported schema extension '{ext}'. Use .json, .yaml, or .yml.")

    if not isinstance(data, dict):
        raise ValueError("Schema root must be a JSON/YAML object.")

    mappings = _normalize_mappings(data.get("mappings"))

    # Resolve prompt or prompt_file (relative to schema file directory)
    prompt_text = ""
    prompt_source = None
    if data.get("prompt_file"):
        p_file = Path(clean_path(str(data["prompt_file"])))
        if not p_file.is_absolute():
            p_file = (path.parent / p_file).resolve()
        if not p_file.is_file():
            raise FileNotFoundError(f"Referenced prompt_file not found: {p_file}")
        prompt_text = p_file.read_text(encoding="utf-8-sig", errors="replace").strip()
        prompt_source = p_file.name
    elif data.get("prompt"):
        prompt_text = str(data["prompt"]).strip()
        prompt_source = f"inline ({path.name})"

    # Presence column (default 'E' for backward compatibility; null/"" disables check)
    if "presence_column" in data:
        raw_pres = data["presence_column"]
        presence_idx = None if raw_pres in (None, "", False) else col_to_index(raw_pres)
    else:
        presence_idx = col_to_index("E")

    # Skip-if-filled column (defaults to first mapped column; null/""/False disables skip check)
    if "skip_if_filled_column" in data:
        raw_skip = data["skip_if_filled_column"]
        skip_check_idx = None if raw_skip in (None, "", False) else col_to_index(raw_skip)
    else:
        skip_check_idx = mappings[0]["col_idx"]

    return {
        "name": str(data.get("name") or path.stem),
        "filename": path.name,
        "model": str(data["model"]).strip() if data.get("model") else None,
        "prompt": prompt_text or None,
        "prompt_source": prompt_source,
        "presence_idx": presence_idx,
        "skip_check_idx": skip_check_idx,
        "mappings": mappings,
    }


def extract_json_path(data: dict, dotted_key: str, default: Any = "") -> Any:
    """Resolve a possibly nested dotted key (e.g. 'suspect_info.perpetrators_count') from a dict."""
    if not isinstance(data, dict):
        return default

    # Direct match first (supports keys that literally contain dots or exact case)
    if dotted_key in data:
        val = data[dotted_key]
    else:
        parts = dotted_key.split(".")
        curr: Any = data
        for part in parts:
            if not isinstance(curr, dict):
                curr = None
                break
            if part in curr:
                curr = curr[part]
            else:
                lower_map = {str(k).lower(): v for k, v in curr.items()}
                if part.lower() in lower_map:
                    curr = lower_map[part.lower()]
                else:
                    curr = None
                    break
        val = curr if curr is not None else default

    # Unwrap {value, evidence} or {count, evidence} objects automatically
    if isinstance(val, dict):
        if "value" in val:
            val = val["value"]
        elif "count" in val:
            val = val["count"]

    return default if val is None else val


def coerce_cell_value(val: Any, value_type: str, default: Any = "") -> Any:
    """Coerce an extracted JSON value into the configured cell type."""
    if value_type == "int":
        try:
            if isinstance(val, bool):
                return 1 if val else 0
            return int(val)
        except Exception:
            return default
    if value_type == "float":
        try:
            return float(val)
        except Exception:
            return default
    if value_type == "bool":
        if isinstance(val, bool):
            return 1 if val else 0
        if isinstance(val, (int, float)):
            return 1 if val else 0
        return 1 if str(val).strip().lower() in ("1", "true", "yes") else 0
    if value_type == "str":
        return "" if val is None else str(val)
    # 'auto'
    if isinstance(val, bool):
        return 1 if val else 0
    if isinstance(val, (dict, list)):
        return json.dumps(val, ensure_ascii=False)
    return val


def apply_schema_to_row(row: list, analysis: dict, schema: dict[str, Any]) -> None:
    """Write mapped JSON fields from `analysis` into `row` in place according to `schema`."""
    mappings = schema["mappings"]
    max_idx = max(m["col_idx"] for m in mappings)
    while len(row) <= max_idx:
        row.append("")

    for m in mappings:
        raw_val = extract_json_path(analysis, m["key"], default=m["default"])
        row[m["col_idx"]] = coerce_cell_value(raw_val, m["type"], default=m["default"])
