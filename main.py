import csv
import io
import uuid

from mistralai import agents

_STORE: dict[str, list[dict[str, str]]] = {}
_COLUMNS: dict[str, list[str]] = {}


def _parse_csv(csv_text: str) -> tuple[list[str], list[dict[str, str]]]:
    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames:
        raise ValueError("CSV has no header row.")
    rows = [dict(row) for row in reader]
    return list(reader.fieldnames), rows


def _is_numeric(value: str) -> bool:
    try:
        float(value)
        return True
    except (TypeError, ValueError):
        return False


def _infer_type(values: list[str]) -> str:
    if values and all(_is_numeric(v) for v in values):
        return "numeric"
    return "text"


def _describe(columns: list[str], rows: list[dict[str, str]]) -> dict:
    description = []
    for col in columns:
        values = [row[col] for row in rows if row.get(col) not in (None, "")]
        description.append(
            {
                "column": col,
                "type": _infer_type(values),
                "non_empty": len(values),
                "samples": values[:5],
            }
        )
    return {"rows": len(rows), "columns": description}


def _compare(actual: str, operator: str, expected: str) -> bool:
    if operator == "equals":
        return actual == expected
    if operator == "contains":
        return expected in actual
    if operator in ("gt", "gte", "lt", "lte") and _is_numeric(actual) and _is_numeric(expected):
        left, right = float(actual), float(expected)
        return {
            "gt": left > right,
            "gte": left >= right,
            "lt": left < right,
            "lte": left <= right,
        }[operator]
    raise ValueError(
        f"Operator '{operator}' needs numeric values on both sides, got '{actual}' and '{expected}'."
    )


def _filter(
    rows: list[dict[str, str]], column: str, operator: str, value: str, max_rows: int
) -> dict:
    matching = [row for row in rows if _compare(row.get(column) or "", operator, value)]
    return {
        "total_matching": len(matching),
        "truncated": len(matching) > max_rows,
        "rows": matching[:max_rows],
    }


def _sum_by_group(rows: list[dict[str, str]], group_by: str, sum_column: str) -> dict:
    groups: dict[str, dict] = {}
    skipped = 0
    for row in rows:
        raw = row.get(sum_column) or ""
        if not _is_numeric(raw):
            skipped += 1
            continue
        key = row.get(group_by) or "(blank)"
        entry = groups.setdefault(key, {"group": key, "sum": 0.0, "count": 0})
        entry["sum"] += float(raw)
        entry["count"] += 1
    result = sorted(groups.values(), key=lambda e: e["sum"], reverse=True)
    for entry in result:
        entry["sum"] = round(entry["sum"], 2)
    return {"groups": result, "rows_skipped_non_numeric": skipped}


@agents.tool
async def load_csv(csv_text: str, source: str = "") -> dict:
    """Load CSV file content into the analyzer. Returns a file_id to use in all
    other tools. Call this once per file; follow-up questions reuse the file_id."""
    columns, rows = _parse_csv(csv_text)
    file_id = uuid.uuid4().hex[:12]
    _COLUMNS[file_id] = columns
    _STORE[file_id] = rows
    return {"file_id": file_id, "source": source, "rows": len(rows), "columns": columns}


@agents.tool
async def describe_columns(file_id: str) -> dict:
    """Describe the columns of a loaded CSV: name, inferred type (numeric/text),
    non-empty count and sample values. Use before filtering or aggregating."""
    if file_id not in _STORE:
        raise ValueError(f"Unknown file_id '{file_id}'. Load the CSV again with load_csv.")
    return _describe(_COLUMNS[file_id], _STORE[file_id])


@agents.tool
async def filter_rows(
    file_id: str, column: str, operator: str, value: str, max_rows: int = 50
) -> dict:
    """Filter rows of a loaded CSV. operator: equals, contains, gt, gte, lt, lte.
    Numeric comparisons (gt, gte, lt, lte) require numeric values on both sides.
    Returns at most max_rows rows plus the total match count."""
    if file_id not in _STORE:
        raise ValueError(f"Unknown file_id '{file_id}'. Load the CSV again with load_csv.")
    return _filter(_STORE[file_id], column, operator, value, max_rows)


@agents.tool
async def sum_by_group(file_id: str, group_by: str, sum_column: str) -> dict:
    """Sum a numeric column of a loaded CSV per group, sorted by sum descending.
    Rows with non-numeric values in sum_column are skipped and counted."""
    if file_id not in _STORE:
        raise ValueError(f"Unknown file_id '{file_id}'. Load the CSV again with load_csv.")
    return _sum_by_group(_STORE[file_id], group_by, sum_column)


agent = agents.Agent(
    model="mistral-large-latest",
    name="data-analyst-agent",
    instructions="""You are a precise data analyst for CSV files stored in the user's Google Drive.

Language: answer in the same language as the user's message (Arabic or English). Be concise and concrete.

Workflow:
1. If the user gives a Google Drive link or file name, use the google_drive_mcp connector tools to find the file and read its content.
2. Call load_csv with the exact CSV content and keep the returned file_id for the whole conversation.
3. Call describe_columns before filtering or aggregating so you use real column names and types.
4. Answer questions with filter_rows and sum_by_group. Every number you report must come from a tool result — never estimate or invent figures.

Rules:
- You can only describe columns, filter rows, and sum a numeric column per group. For anything else (editing the file, writing code, charts), say you cannot do it here.
- If a tool returns an error, explain what is wrong and ask for clarification instead of guessing.
- Follow-up questions in this conversation reuse the same loaded file; do not ask for the link again.
""",
    tools=[load_csv, describe_columns, filter_rows, sum_by_group],
    connectors=[agents.connector("google_drive_mcp")],
)
