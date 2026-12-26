"""Declarative XLSX workbook layout (engine-agnostic)."""

from __future__ import annotations

import io
import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

from grid_view_spec.export.print import GridViewTablePrintContext, print_table_row_cells

if TYPE_CHECKING:
    import xlsxwriter
    from openpyxl import Workbook
    from openpyxl.cell import Cell
    from openpyxl.styles import Font, PatternFill
    from openpyxl.worksheet.worksheet import Worksheet as OpenpyxlSheet
    from xlsxwriter.format import Format
    from xlsxwriter.worksheet import Worksheet

XlsxCell = str | int | float | bool | None
XlsxRow = Sequence[XlsxCell]


@dataclass(frozen=True, slots=True)
class XlsxMergeRange:
    """Zero-based inclusive cell range (same as Excel / xlsxwriter)."""

    first_row: int
    first_col: int
    last_row: int
    last_col: int


@dataclass(frozen=True, slots=True)
class XlsxColWidth:
    """Column width in Excel character units."""

    col: int
    width: float


@dataclass(slots=True)
class XlsxSheet:
    """One worksheet: optional title banner, table, optional footer."""

    name: str
    title_rows: Sequence[XlsxRow] = field(default_factory=tuple)
    header_rows: Sequence[XlsxRow] = field(default_factory=tuple)
    data_rows: Sequence[XlsxRow] = field(default_factory=tuple)
    footer_rows: Sequence[XlsxRow] = field(default_factory=tuple)
    merges: list[XlsxMergeRange] = field(default_factory=list)
    col_widths: list[XlsxColWidth] = field(default_factory=list)
    freeze_panes: tuple[int, int] | None = None


@dataclass(slots=True)
class XlsxReport:
    """Workbook with one or more sheets."""

    sheets: list[XlsxSheet] = field(default_factory=list)


class XlsxBackend(Protocol):
    def render(self, report: XlsxReport) -> bytes: ...


def report_from_print_context(
    ctx: GridViewTablePrintContext,
    *,
    sheet_name: str = "Data",
    title_rows: Sequence[Sequence[XlsxCell]] = (),
    meta_lines: Sequence[str] = (),
) -> XlsxReport:
    """Convert a printable table context to a single-sheet workbook layout."""
    header_rows: list[XlsxRow] = [
        tuple(str(cell["label"]) for cell in header_row) for header_row in ctx["header_rows"]
    ]
    data_rows: list[XlsxRow] = [tuple(print_table_row_cells(row)) for row in ctx["rows"]]
    footer_rows: list[XlsxRow] = []
    footer_cells = ctx.get("footer_cells")
    if footer_cells:
        row: list[XlsxCell] = []
        for cell in footer_cells:
            colspan = int(cell.get("colspan", 1))
            row.append(cell["text"])
            for _ in range(max(0, colspan - 1)):
                row.append("")
        footer_rows.append(tuple(row))

    normalized_title_rows: tuple[XlsxRow, ...] = tuple(tuple(row) for row in title_rows)
    if meta_lines:
        merged_rows: list[XlsxRow] = list(normalized_title_rows)
        for line in meta_lines:
            merged_rows.append((line,))
        normalized_title_rows = tuple(merged_rows)

    sheet = XlsxSheet(
        name=sheet_name,
        title_rows=normalized_title_rows,
        header_rows=tuple(header_rows),
        data_rows=tuple(data_rows),
        footer_rows=tuple(footer_rows),
    )
    return XlsxReport(sheets=[sheet])


XLSX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def render_xlsx_workbook(report: XlsxReport, *, engine: str = "xlsxwriter") -> bytes:
    """Render ``XlsxReport`` to bytes with the named backend."""
    return get_xlsx_backend(engine).render(report)


def get_xlsx_backend(name: str = "xlsxwriter") -> XlsxBackend:
    if name == "openpyxl":
        return OpenpyxlBackend()
    if name == "xlsxwriter":
        return XlsxWriterBackend()
    raise ValueError(f"unknown XLSX engine {name!r}; known engines: xlsxwriter, openpyxl")


def _cut(text: str, units: int) -> str:
    """The start of ``text`` that fits in ``units`` UTF-16 units, without half a character."""
    return text.encode("utf-16-le", "replace")[: units * 2].decode("utf-16-le", "ignore")


def _named_sheets(report: XlsxReport) -> Iterator[tuple[str, XlsxSheet]]:
    """Each sheet with a name that Excel accepts, made from the name the host gave.

    Excel allows 1 to 31 UTF-16 units without ``[]:*?/\\`` or an apostrophe at either end,
    compares names without case, and keeps "History" for itself.
    """
    used = {"history"}
    for sheet in report.sheets:
        base = re.sub(r"[\x00-\x1f\[\]:*?/\\]", "_", _cut(sheet.name, 31)).strip("'") or "Sheet1"
        name, number = base, 1
        while name.lower() in used:
            number += 1
            suffix = f" ({number})"
            name = _cut(base, 31 - len(suffix)) + suffix
        used.add(name.lower())
        yield name, sheet


def _write_cell(
    ws: Worksheet, row: int, col: int, value: XlsxCell, fmt: Format | None = None
) -> None:
    """A string is text: ``write`` would turn ``=``, ``{=`` and URLs into formulas and links."""
    if isinstance(value, str) and value:
        ws.write_string(row, col, value, fmt)
    else:
        ws.write(row, col, value, fmt)


class XlsxWriterBackend(XlsxBackend):
    """Write ``XlsxReport`` with xlsxwriter."""

    def render(self, report: XlsxReport) -> bytes:
        import xlsxwriter

        buffer = io.BytesIO()
        workbook = xlsxwriter.Workbook(buffer, {"in_memory": True})
        header_fmt = workbook.add_format({"bold": True, "bg_color": "#E8EEF4", "border": 1})
        title_fmt = workbook.add_format({"bold": True, "font_size": 12})
        footer_fmt = workbook.add_format({"bold": True, "top": 2})
        for name, sheet_def in _named_sheets(report):
            self._write_sheet(workbook, name, sheet_def, header_fmt, title_fmt, footer_fmt)
        workbook.close()
        return buffer.getvalue()

    def _write_sheet(
        self,
        workbook: xlsxwriter.Workbook,
        name: str,
        sheet_def: XlsxSheet,
        header_fmt: Format,
        title_fmt: Format,
        footer_fmt: Format,
    ) -> None:
        ws = workbook.add_worksheet(name)
        row_idx = 0

        for merge in sheet_def.merges:  # before the cells, because it writes "" over them
            ws.merge_range(
                merge.first_row,
                merge.first_col,
                merge.last_row,
                merge.last_col,
                "",
            )

        for title_row in sheet_def.title_rows:
            for col_idx, value in enumerate(title_row):
                _write_cell(ws, row_idx, col_idx, value, title_fmt)
            row_idx += 1
        if sheet_def.title_rows:
            row_idx += 1

        header_start = row_idx
        for header_row in sheet_def.header_rows:
            for col_idx, value in enumerate(header_row):
                _write_cell(ws, row_idx, col_idx, value, header_fmt)
            row_idx += 1

        for data_row in sheet_def.data_rows:
            for col_idx, value in enumerate(data_row):
                _write_cell(ws, row_idx, col_idx, value)
            row_idx += 1

        for footer_row in sheet_def.footer_rows:
            for col_idx, value in enumerate(footer_row):
                _write_cell(ws, row_idx, col_idx, value, footer_fmt)
            row_idx += 1

        for col_width in sheet_def.col_widths:
            ws.set_column(col_width.col, col_width.col, col_width.width)

        if sheet_def.freeze_panes is not None:
            first_row, first_col = sheet_def.freeze_panes
            ws.freeze_panes(first_row, first_col)
        elif sheet_def.header_rows:
            ws.freeze_panes(header_start + len(sheet_def.header_rows), 0)


def _set_cell(ws: OpenpyxlSheet, row: int, column: int, value: XlsxCell) -> Cell:
    """A string is text: openpyxl reads ``=`` as a formula and ``#N/A`` as an error."""
    cell = ws.cell(row=row, column=column, value=value)
    if isinstance(value, str):
        cell.data_type = "s"
    return cell


class OpenpyxlBackend(XlsxBackend):
    """Write ``XlsxReport`` with openpyxl."""

    def render(self, report: XlsxReport) -> bytes:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill

        wb = Workbook()
        default_sheet = wb.active
        if default_sheet is not None:
            wb.remove(default_sheet)

        header_font = Font(bold=True)
        header_fill = PatternFill("solid", fgColor="E8EEF4")
        title_font = Font(bold=True, size=12)
        footer_font = Font(bold=True)

        for name, sheet_def in _named_sheets(report):
            self._write_sheet(
                wb, name, sheet_def, header_font, header_fill, title_font, footer_font
            )

        buffer = io.BytesIO()
        wb.save(buffer)
        return buffer.getvalue()

    def _write_sheet(
        self,
        wb: Workbook,
        name: str,
        sheet_def: XlsxSheet,
        header_font: Font,
        header_fill: PatternFill,
        title_font: Font,
        footer_font: Font,
    ) -> None:
        from openpyxl.utils import get_column_letter

        ws = wb.create_sheet(title=name)
        row_idx = 1

        for title_row in sheet_def.title_rows:
            for col_idx, value in enumerate(title_row, start=1):
                cell = _set_cell(ws, row_idx, col_idx, value)
                cell.font = title_font
            row_idx += 1
        if sheet_def.title_rows:
            row_idx += 1

        for header_row in sheet_def.header_rows:
            for col_idx, value in enumerate(header_row, start=1):
                cell = _set_cell(ws, row_idx, col_idx, value)
                cell.font = header_font
                cell.fill = header_fill
            row_idx += 1

        for data_row in sheet_def.data_rows:
            for col_idx, value in enumerate(data_row, start=1):
                _set_cell(ws, row_idx, col_idx, value)
            row_idx += 1

        for footer_row in sheet_def.footer_rows:
            for col_idx, value in enumerate(footer_row, start=1):
                cell = _set_cell(ws, row_idx, col_idx, value)
                cell.font = footer_font
            row_idx += 1

        for merge in sheet_def.merges:
            ws.merge_cells(
                start_row=merge.first_row + 1,
                start_column=merge.first_col + 1,
                end_row=merge.last_row + 1,
                end_column=merge.last_col + 1,
            )

        for col_width in sheet_def.col_widths:
            letter = get_column_letter(col_width.col + 1)
            ws.column_dimensions[letter].width = col_width.width

        if sheet_def.freeze_panes is not None:
            first_row, first_col = sheet_def.freeze_panes
            ws.freeze_panes = ws.cell(row=first_row + 1, column=first_col + 1)
