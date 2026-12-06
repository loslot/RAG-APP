"""
Spreadsheet loaders (.xlsx, .csv).

Tables are hard for embeddings: a row like "12 | 4.5 | yes" means nothing
alone. So every row is written WITH its column headers:
    "Province: Takeo | Year: 2013 | Yield: 3.2"
Each row ends with a newline, so the chunker keeps rows together.
"""

import csv
from pathlib import Path

from openpyxl import load_workbook

from .base import LoadedDocument, LoaderError, Page, clean_text

ROWS_PER_PAGE = 50  # CSV files have no pages; group rows into blocks


def _fmt(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _rows_to_text(header: list[str], rows: list[list[str]]) -> str:
    lines = []
    for row in rows:
        pairs = [
            f"{header[i] if i < len(header) and header[i] else f'col{i + 1}'}: {v}"
            for i, v in enumerate(row)
            if v
        ]
        if pairs:
            lines.append(" | ".join(pairs))
    return "\n".join(lines)


def load_xlsx(path: Path) -> LoadedDocument:
    try:
        # read_only = streams big files; data_only = formula RESULTS, not formulas
        wb = load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:
        raise LoaderError(f"Could not open Excel file '{path.name}': {exc}") from exc

    doc = LoadedDocument(file_name=path.name, file_type="xlsx")
    try:
        for number, ws in enumerate(wb.worksheets, start=1):
            rows = [[_fmt(v) for v in row] for row in ws.iter_rows(values_only=True)]
            rows = [r for r in rows if any(r)]  # drop empty rows
            if not rows:
                continue
            header, body = rows[0], rows[1:] or [rows[0]]
            text = clean_text(f"Sheet: {ws.title}\n" + _rows_to_text(header, body))
            doc.pages.append(Page(text=text, page=number, label=f"sheet {ws.title}"))
    finally:
        wb.close()

    if not doc.pages:
        raise LoaderError(f"'{path.name}' has no data.")
    return doc


def load_csv(path: Path) -> LoadedDocument:
    try:
        with path.open(encoding="utf-8-sig", newline="") as f:
            sample = f.read(4096)
            f.seek(0)
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
            except csv.Error:
                dialect = csv.excel  # default: comma-separated
            rows = [[c.strip() for c in r] for r in csv.reader(f, dialect)]
    except UnicodeDecodeError as exc:
        raise LoaderError(f"'{path.name}' is not valid UTF-8. Re-save it as UTF-8.") from exc

    rows = [r for r in rows if any(r)]
    if not rows:
        raise LoaderError(f"'{path.name}' is empty.")

    header, body = rows[0], rows[1:]
    doc = LoadedDocument(file_name=path.name, file_type="csv")
    for block, start in enumerate(range(0, len(body), ROWS_PER_PAGE), start=1):
        part = body[start : start + ROWS_PER_PAGE]
        first, last = start + 2, start + 1 + len(part)  # +2: 1-based + header row
        text = clean_text(_rows_to_text(header, part))
        if text:
            doc.pages.append(Page(text=text, page=block, label=f"rows {first}–{last}"))

    if not doc.pages:
        raise LoaderError(f"'{path.name}' has a header but no data rows.")
    return doc
