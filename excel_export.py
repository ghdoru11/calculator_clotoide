"""Export Excel (.xlsx) cross-platform folosind openpyxl, in formatul plansei/Seminar S6."""
from __future__ import annotations

import io
import math
from typing import Any, Sequence

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from table_views import clothoid_table_rows


THIN = Side(style="thin", color="374151")
MEDIUM = Side(style="medium", color="111827")

FILL_HEADER = PatternFill(start_color="F2F2F2", end_color="F2F2F2", fill_type="solid")
FILL_SECTION = PatternFill(start_color="E5E7EB", end_color="E5E7EB", fill_type="solid")
FILL_ZEBRA = PatternFill(start_color="FAFAFA", end_color="FAFAFA", fill_type="solid")

FONT_TITLE = Font(name="Arial", size=12, bold=True, color="111827")
FONT_HEADER = Font(name="Arial", size=10, bold=True, color="111827")
FONT_CELL = Font(name="Arial", size=10, bold=False, color="111827")
FONT_BOLD = Font(name="Arial", size=10, bold=True, color="111827")

ALIGN_CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
ALIGN_LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)
ALIGN_RIGHT = Alignment(horizontal="right", vertical="center", wrap_text=True)


def _apply_border_range(ws, min_row: int, min_col: int, max_row: int, max_col: int, outer_medium: bool = True) -> None:
    for r in range(min_row, max_row + 1):
        for c in range(min_col, max_col + 1):
            ws.cell(row=r, column=c).border = Border(
                left=MEDIUM if (outer_medium and c == min_col) else THIN,
                right=MEDIUM if (outer_medium and c == max_col) else THIN,
                top=MEDIUM if (outer_medium and r == min_row) else THIN,
                bottom=MEDIUM if (outer_medium and r == max_row) else THIN,
            )


def _write_cell(
    ws,
    row: int,
    col: int,
    value: Any,
    *,
    font=FONT_CELL,
    align=ALIGN_CENTER,
    fill=None,
    num_format: str | None = None,
) -> None:
    cell = ws.cell(row=row, column=col)
    if value is None:
        cell.value = "∞"
    elif isinstance(value, float):
        if math.isinf(value):
            cell.value = "∞" if value > 0 else "-∞"
        elif math.isnan(value):
            cell.value = "—"
        else:
            cell.value = value
            if num_format:
                cell.number_format = num_format
    else:
        cell.value = value
        if isinstance(value, int) and num_format:
            cell.number_format = num_format
    cell.font = font
    cell.alignment = align
    if fill is not None:
        cell.fill = fill


def _write_side_box(ws, start_row: int, start_col: int, items: Sequence[tuple[str, Any, int]]) -> int:
    r = start_row
    for label, val, dec in items:
        _write_cell(ws, r, start_col, label, font=FONT_HEADER, align=ALIGN_RIGHT, fill=FILL_HEADER)
        fmt = "0" if dec == 0 else ("0." + "0" * dec)
        _write_cell(
            ws, r, start_col + 1, val,
            font=FONT_CELL, align=ALIGN_RIGHT,
            num_format=fmt if not isinstance(val, str) else None,
        )
        ws.row_dimensions[r].height = max(ws.row_dimensions[r].height or 0, 19)
        r += 1
    if items:
        _apply_border_range(ws, start_row, start_col, r - 1, start_col + 1, outer_medium=True)
    return r


def _write_clothoid_table(
    ws,
    start_row: int,
    points: list[dict],
    *,
    title: str = "Curbă — Clotoidă",
    capat_label: str = "Hi",
    origine_label: str = "Oi",
) -> int:
    A, rows = clothoid_table_rows(points, capat_label=capat_label, origine_label=origine_label)

    ws.merge_cells(start_row=start_row, start_column=1, end_row=start_row, end_column=11)
    _write_cell(ws, start_row, 1, title, font=FONT_TITLE, align=ALIGN_LEFT)
    _write_cell(ws, start_row, 13, "A =", font=FONT_HEADER, align=ALIGN_RIGHT, fill=FILL_HEADER)
    _write_cell(ws, start_row, 14, A, font=FONT_BOLD, align=ALIGN_RIGHT, num_format="0.000")
    _apply_border_range(ws, start_row, 13, start_row, 14, outer_medium=True)
    ws.row_dimensions[start_row].height = 22

    r_h1 = start_row + 1
    r_h2 = start_row + 2
    ws.row_dimensions[r_h1].height = 22
    ws.row_dimensions[r_h2].height = 20

    merges = [
        (r_h1, 1, r_h2, 1, "Pichet"),
        (r_h1, 2, r_h1, 2, "α"),
        (r_h1, 3, r_h1, 5, "Coordonate polare"),
        (r_h1, 6, r_h1, 9, "Coordonate carteziene"),
        (r_h1, 10, r_h1, 11, "Lungime arc clotoidă"),
        (r_h1, 12, r_h1, 13, "Raza de curbură"),
        (r_h1, 14, r_h1, 14, "γ"),
    ]
    for r1, c1, r2, c2, text in merges:
        if (r1, c1) != (r2, c2):
            ws.merge_cells(start_row=r1, start_column=c1, end_row=r2, end_column=c2)
        _write_cell(ws, r1, c1, text, font=FONT_HEADER, align=ALIGN_CENTER, fill=FILL_HEADER)

    subheaders = [
        (2, "(g c cc)"),
        (3, "r1"), (4, "r (m)"), (5, "φ (g c cc)"),
        (6, "x1"), (7, "x (m)"), (8, "y1"), (9, "y (m)"),
        (10, "s1"), (11, "s (m)"), (12, "ρ1"), (13, "ρ (m)"),
        (14, "(g c cc)"),
    ]
    for c, text in subheaders:
        _write_cell(ws, r_h2, c, text, font=FONT_HEADER, align=ALIGN_CENTER, fill=FILL_HEADER)

    fmt_by_col = {
        2: "0.0000", 3: "0.0000", 4: "0.00", 5: "0.0000",
        6: "0.0000", 7: "0.00", 8: "0.0000", 9: "0.00",
        10: "0.0000", 11: "0.00", 12: "0.0000", 13: "0.00",
        14: "0.0000",
    }

    r = r_h2 + 1
    for idx, rec in enumerate(rows):
        fill = FILL_ZEBRA if idx % 2 == 1 else None
        for col_idx, val in enumerate(rec, start=1):
            font = FONT_BOLD if col_idx == 1 else FONT_CELL
            _write_cell(ws, r, col_idx, val, font=font, align=ALIGN_CENTER, fill=fill, num_format=fmt_by_col.get(col_idx))
        ws.row_dimensions[r].height = 19
        r += 1

    _apply_border_range(ws, r_h1, 1, r - 1, 14, outer_medium=True)
    return r


def _write_clc_arc_table(
    ws,
    start_row: int,
    points: list[dict],
    *,
    title: str = "Curbă — Arc de cerc intermediar",
    capat_label: str = "Hi",
    origine_label: str = "Oi",
    side_items: Sequence[tuple[str, Any, int]] | None = None,
) -> int:
    ws.merge_cells(start_row=start_row, start_column=1, end_row=start_row, end_column=10)
    _write_cell(ws, start_row, 1, title, font=FONT_TITLE, align=ALIGN_LEFT)
    ws.row_dimensions[start_row].height = 22

    r_h1 = start_row + 1
    r_h2 = start_row + 2
    ws.row_dimensions[r_h1].height = 26
    ws.row_dimensions[r_h2].height = 20

    merges = [
        (r_h1, 1, r_h2, 1, "Pichet"),
        (r_h1, 2, r_h1, 3, f"Coord. pol. față de {capat_label}"),
        (r_h1, 4, r_h1, 5, f"Coord. cart. față de {capat_label}"),
        (r_h1, 6, r_h1, 7, f"Coord. cart. față de {origine_label}"),
        (r_h1, 8, r_h1, 9, f"Coord. pol. față de {origine_label}"),
        (r_h1, 10, r_h2, 10, "Lungime\narc de cerc"),
    ]
    for r1, c1, r2, c2, text in merges:
        if (r1, c1) != (r2, c2):
            ws.merge_cells(start_row=r1, start_column=c1, end_row=r2, end_column=c2)
        _write_cell(ws, r1, c1, text, font=FONT_HEADER, align=ALIGN_CENTER, fill=FILL_HEADER)

    subheaders = [
        (2, "φ' (g c cc)"), (3, "r' (m)"),
        (4, "x' (m)"), (5, "y' (m)"),
        (6, "x (m)"), (7, "y (m)"),
        (8, "φ (g c cc)"), (9, "r (m)"),
    ]
    for c, text in subheaders:
        _write_cell(ws, r_h2, c, text, font=FONT_HEADER, align=ALIGN_CENTER, fill=FILL_HEADER)

    fmt_by_col = {
        2: "0.0000", 3: "0.00", 4: "0.00", 5: "0.00",
        6: "0.00", 7: "0.00", 8: "0.0000", 9: "0.00", 10: "0.00",
    }

    r = r_h2 + 1
    for idx, p in enumerate(points):
        fill = FILL_ZEBRA if idx % 2 == 1 else None
        vals = [
            p["pichet"], p["phi_g"], p["r_m"],
            p["x_local_m"], p["y_local_m"],
            p["x_global_m"], p["y_global_m"],
            p["phi_global_g"], p["r_global_m"], p["c_m"],
        ]
        for col_idx, val in enumerate(vals, start=1):
            font = FONT_BOLD if col_idx == 1 else FONT_CELL
            _write_cell(ws, r, col_idx, val, font=font, align=ALIGN_CENTER, fill=fill, num_format=fmt_by_col.get(col_idx))
        ws.row_dimensions[r].height = 19
        r += 1

    _apply_border_range(ws, r_h1, 1, r - 1, 10, outer_medium=True)

    r_side_end = r
    if side_items:
        r_side_end = _write_side_box(ws, r_h1, 12, side_items)
    return max(r, r_side_end)


def _write_simple_arc_table(
    ws,
    start_row: int,
    points: list[dict],
    *,
    C_total_m: float | None = None,
    title: str = "Curbă — Arc de cerc",
    side_items: Sequence[tuple[str, Any, int]] | None = None,
) -> int:
    ws.merge_cells(start_row=start_row, start_column=1, end_row=start_row, end_column=6)
    _write_cell(ws, start_row, 1, title, font=FONT_TITLE, align=ALIGN_LEFT)
    ws.row_dimensions[start_row].height = 22

    r_h1 = start_row + 1
    r_h2 = start_row + 2
    ws.row_dimensions[r_h1].height = 26
    ws.row_dimensions[r_h2].height = 20

    merges = [
        (r_h1, 1, r_h2, 1, "Pichet"),
        (r_h1, 2, r_h1, 3, "Coordonate polare"),
        (r_h1, 4, r_h1, 5, "Coord. carteziene"),
        (r_h1, 6, r_h2, 6, "Lungime arc de\ncerc Ci (m)"),
    ]
    for r1, c1, r2, c2, text in merges:
        if (r1, c1) != (r2, c2):
            ws.merge_cells(start_row=r1, start_column=c1, end_row=r2, end_column=c2)
        _write_cell(ws, r1, c1, text, font=FONT_HEADER, align=ALIGN_CENTER, fill=FILL_HEADER)

    for c, text in [(2, "φ (g c cc)"), (3, "ri (m)"), (4, "xi (m)"), (5, "yi (m)")]:
        _write_cell(ws, r_h2, c, text, font=FONT_HEADER, align=ALIGN_CENTER, fill=FILL_HEADER)

    fmt_by_col = {2: "0.0000", 3: "0.00", 4: "0.00", 5: "0.00", 6: "0.00"}
    r = r_h2 + 1
    for idx, p in enumerate(points):
        fill = FILL_ZEBRA if idx % 2 == 1 else None
        vals = [p["pichet"], p["phi_g"], p["r_m"], p["x_local_m"], p["y_local_m"], p["c_m"]]
        for col_idx, val in enumerate(vals, start=1):
            font = FONT_BOLD if col_idx == 1 else FONT_CELL
            _write_cell(ws, r, col_idx, val, font=font, align=ALIGN_CENTER, fill=fill, num_format=fmt_by_col.get(col_idx))
        ws.row_dimensions[r].height = 19
        r += 1

    _apply_border_range(ws, r_h1, 1, r - 1, 6, outer_medium=True)

    if C_total_m is not None:
        _write_cell(ws, r, 5, "C =", font=FONT_HEADER, align=ALIGN_RIGHT, fill=FILL_HEADER)
        _write_cell(ws, r, 6, C_total_m, font=FONT_BOLD, align=ALIGN_CENTER, num_format="0.00")
        _apply_border_range(ws, r, 5, r, 6, outer_medium=True)
        ws.row_dimensions[r].height = 20
        r += 1

    r_side_end = r
    if side_items:
        r_side_end = _write_side_box(ws, r_h1, 8, side_items)
    return max(r, r_side_end)


def _write_summary_sheet(ws, summary: dict[str, Any]) -> None:
    ws.title = "Elemente_principale"
    _write_cell(ws, 1, 1, "PARAMETRU", font=FONT_HEADER, align=ALIGN_CENTER, fill=FILL_SECTION)
    _write_cell(ws, 1, 2, "VALOARE", font=FONT_HEADER, align=ALIGN_CENTER, fill=FILL_SECTION)
    ws.row_dimensions[1].height = 22

    r = 2

    def write_block(block_title: str, data: dict[str, Any]) -> None:
        nonlocal r
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=2)
        _write_cell(ws, r, 1, block_title, font=FONT_HEADER, align=ALIGN_LEFT, fill=FILL_HEADER)
        ws.row_dimensions[r].height = 20
        r += 1
        for k, v in data.items():
            if isinstance(v, (dict, list)):
                continue
            _write_cell(ws, r, 1, str(k), font=FONT_CELL, align=ALIGN_LEFT)
            if isinstance(v, bool):
                _write_cell(ws, r, 2, "Da" if v else "Nu", font=FONT_CELL, align=ALIGN_RIGHT)
            elif isinstance(v, float):
                _write_cell(ws, r, 2, v, font=FONT_CELL, align=ALIGN_RIGHT, num_format="0.000000")
            else:
                _write_cell(ws, r, 2, "—" if v is None else v, font=FONT_CELL, align=ALIGN_RIGHT)
            ws.row_dimensions[r].height = 18
            r += 1

    nested_keys = [
        ("geometrie_CLC", "Geometrie racordare CLC"),
        ("geometrie_CC", "Geometrie racordare CC (Clotoidă – Clotoidă)"),
        ("clotoida_reala", "Clotoida reală"),
        ("clotoida_baza_A_1", "Anexa I — Clotoida de bază (A = 1)"),
        ("rapoarte_anexa_II", "Anexa II — Rapoarte independente de A"),
    ]
    has_nested = any(k in summary and isinstance(summary[k], dict) for k, _ in nested_keys)
    if not has_nested:
        write_block("Elemente geometrice", summary)
    else:
        for k, label in nested_keys:
            if k in summary and isinstance(summary[k], dict):
                write_block(label, summary[k])

    _apply_border_range(ws, 1, 1, r - 1, 2, outer_medium=True)
    ws.column_dimensions["A"].width = 36
    ws.column_dimensions["B"].width = 24
    ws.freeze_panes = "A2"


def build_excel_bytes(
    mode: str,
    summary: dict[str, Any],
    tables: dict[str, list[dict]],
    meta_by_table: dict[str, dict[str, Any]] | None = None,
) -> bytes:
    """Genereaza fisierul .xlsx complet in memorie (compatibil Streamlit Cloud / Linux / Windows)."""
    meta_by_table = meta_by_table or {}
    wb = Workbook()
    ws = wb.active
    ws.title = "Trasare"

    row = 1
    if "clotoida_intrare" in tables:
        m = meta_by_table.get("clotoida_intrare", {})
        row = _write_clothoid_table(
            ws, row, tables["clotoida_intrare"],
            title=m.get("heading", "Curbă — Clotoidă"),
            capat_label=m.get("capat_label", "Hi"),
            origine_label=m.get("origine_label", "Oi"),
        )
        row += 1
        if "arc_central_Oi_0_0" in tables:
            ma = meta_by_table.get("arc_central_Oi_0_0", {})
            row = _write_clc_arc_table(
                ws, row, tables["arc_central_Oi_0_0"],
                title=ma.get("heading", "Curbă — Arc de cerc intermediar"),
                capat_label=ma.get("capat_label", "Hi"),
                origine_label=ma.get("origine_label", "Oi"),
                side_items=ma.get("side_items"),
            )
        widths = [9, 12, 10, 10, 12, 10, 10, 10, 10, 10, 10, 14, 14, 12]
        for idx, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(idx)].width = w

    elif "arc_cerc" in tables:
        m = meta_by_table.get("arc_cerc", {})
        row = _write_simple_arc_table(
            ws, row, tables["arc_cerc"],
            C_total_m=m.get("C_total_m"),
            title=m.get("heading", "Curbă — Arc de cerc"),
            side_items=m.get("side_items"),
        )
        for idx, w in enumerate([10, 14, 12, 12, 12, 16, 4, 20, 14], start=1):
            ws.column_dimensions[get_column_letter(idx)].width = w

    elif "clotoida" in tables:
        m = meta_by_table.get("clotoida", {})
        row = _write_clothoid_table(
            ws, row, tables["clotoida"],
            title=m.get("heading", "Curbă — Clotoidă"),
            capat_label=m.get("capat_label", "Hi"),
            origine_label=m.get("origine_label", "Oi"),
        )
        if m.get("side_items"):
            row += 1
            _write_side_box(ws, row, 1, m["side_items"])
        widths = [18, 13, 10, 10, 12, 10, 10, 10, 10, 10, 10, 10, 11, 12]
        for idx, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(idx)].width = w

    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0

    ws_sum = wb.create_sheet()
    _write_summary_sheet(ws_sum, summary)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
