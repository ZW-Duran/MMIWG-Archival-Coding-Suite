# BatchCoder Custom Schema Specification (`.json` / `.yaml`)

`BatchCoder` supports loading external **`.json`**, **`.yaml`**, or **`.yml`** schema files so researchers can define reusable, repeatable prompt-to-CSV column mappings without modifying Python code.

---

## 1. Schema Structure & Fields

| Field | Required | Default | Description |
| :--- | :---: | :--- | :--- |
| `name` | No | Filename stem | Human-readable name displayed in the UI and batch logs. |
| `model` | No | Current UI selection | Optional Gemini/Gemma model ID (e.g., `"gemma-4-31b-it"`) or Local LLM model name. Automatically selects/adds this model in the UI when loaded. |
| `prompt_file` | Conditional* | — | Path to an external `.txt` prompt file (UTF-8 / UTF-8 BOM and `~` supported). Relative paths are resolved relative to the schema file's directory. |
| `prompt` | Conditional* | — | Inline system prompt string (used if `prompt_file` is omitted). |
| `presence_column` | No | `"E"` | Excel/Sheets column letter that must be non-empty for a row to be processed. Set to `null` or `""` to process all non-header rows. |
| `skip_if_filled_column` | No | First mapped column | Column letter checked to skip already-coded rows (resume mode). Set to `null` or `""` to re-code all eligible rows. |
| `mappings` | **Yes** | — | Maps JSON output keys (supports nested dot-paths like `"suspect_info.perpetrators_count"`) to target CSV columns. |

*\*Note: Either `prompt_file` or `prompt` should be set in the schema, **or** you can load an external `.txt` prompt separately in the `BatchCoder` UI (which overrides the schema's prompt if both are present).*

---

## 2. Mapping Formats

### Shorthand Dictionary (Recommended)
```json
{
  "name": "MMIWG Part 1 Custom Schema",
  "model": "gemma-4-31b-it",
  "presence_column": "E",
  "skip_if_filled_column": "P",
  "prompt_file": "./part1_prompt.txt",
  "mappings": {
    "mmiwg_mentioned": "P",
    "mmiwg_movement": "Q",
    "specific_case": "R",
    "multiple_cases": "S",
    "legal_protection": "T",
    "family_friends_referenced": "W",
    "details_victim_life": "X",
    "details_perpetrator": "Y"
  }
}
```

### Typed Object & Nested Dot-Path Format (YAML Example)
```yaml
name: Policy & Suspects Custom Schema
model: gemini-3.5-flash-lite
presence_column: E
skip_if_filled_column: AK
prompt_file: ./custom_prompt.txt

mappings:
  suspect_info.perpetrators_count:
    column: AK
    type: int
    default: 0
  suspect_info.perpetrators_race:
    column: AL
    type: str
    default: ""
  counts.murdered_id_female:
    column: AP
    type: int
    default: 0
```

### Supported `type` Values
* `auto` *(default)*: Preserves integers/strings directly; serializes lists/dicts to JSON strings.
* `int`: Coerces to integer (`bool` → `1`/`0`), falling back to `default` (default `0`).
* `float`: Coerces to float, falling back to `default`.
* `bool`: Coerces `"1"`, `"true"`, `"yes"`, `true` → `1`, otherwise `0`.
* `str`: Coerces to string (`None` → `""`).

### Automatic `{value, evidence}` Unwrapping
If your prompt returns nested evidence objects such as:
```json
{
  "mmiwg_mentioned": {
    "value": 1,
    "evidence": "Exact quote from article..."
  }
}
```
`BatchCoder` automatically extracts `"value"` (or `"count"`) when writing the CSV cell, so both `BATCH_PROMPTS`-style flat JSON and `WEB_PROMPTS`-style evidence JSON work seamlessly.
