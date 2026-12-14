"""Tabele de trasare formatate conform plansei si Seminarului S6.
Acest modul formateaza doar vizual datele calculate; nu modifica geometria.
"""
from __future__ import annotations

from html import escape
import math
from typing import Any, Sequence


STYLE = """<style>
.trasare-block { display:flex; flex-wrap:wrap; align-items:flex-start; gap:16px; margin:.35rem 0 1.25rem; }
.trasare-main { flex:1 1 760px; min-width:0; }
.trasare-wrap { overflow-x:auto; width:100%; border:1px solid #1f2937; border-radius:2px; background:#fff; }
.trasare-top { display:flex; justify-content:space-between; align-items:center; gap:12px;
  padding:6px 10px; background:#fff; border-bottom:1px solid #1f2937; font-family:Arial,Helvetica,sans-serif; }
.trasare-title-text { font-size:14px; font-weight:700; color:#111827; }
.trasare-badge { display:inline-flex; border:1px solid #1f2937; font-size:13px; color:#111827; }
.trasare-badge span { padding:2px 8px; }
.trasare-badge span:first-child { background:#f3f4f6; font-weight:600; border-right:1px solid #1f2937; }
.trasare-badge span:last-child { font-variant-numeric:tabular-nums; font-weight:600; }
.trasare { border-collapse:collapse; background:#fff; color:#111827; width:100%;
  font-family:Arial,Helvetica,sans-serif; font-size:12.5px; font-variant-numeric:tabular-nums; }
.trasare th,.trasare td { border:1px solid #374151; padding:4px 7px; text-align:center; vertical-align:middle; white-space:nowrap; }
.trasare thead th { background:#f3f4f6; font-weight:600; }
.trasare tbody tr:nth-child(even) td { background:#fafafa; }
.trasare tbody tr:hover td { background:#eff6ff; }
.trasare tbody td:first-child { font-weight:600; }
.trasare tfoot td { background:#f9fafb; font-weight:700; }
.trasare-side { flex:0 0 auto; border:1px solid #1f2937; border-radius:2px; background:#fff; }
.trasare-side table { border-collapse:collapse; font-family:Arial,Helvetica,sans-serif; font-size:12.5px; color:#111827; }
.trasare-side td { border:1px solid #374151; padding:4px 8px; white-space:nowrap; font-variant-numeric:tabular-nums; }
.trasare-side td:first-child { background:#f3f4f6; font-weight:600; text-align:right; }
.trasare-side td:last-child { text-align:right; }
</style>"""


def num(value: Any, digits: int = 4) -> str:
    if value is None:
        return "∞"
    if isinstance(value, (int, float)):
        if math.isinf(value):
            return "∞" if value > 0 else "−∞"
        if math.isnan(value):
            return "—"
        return f"{value:.{digits}f}"
    return escape(str(value))


def _th(text: str, *, colspan: int = 1, rowspan: int = 1) -> str:
    attrs = (f' colspan="{colspan}"' if colspan > 1 else "") + (f' rowspan="{rowspan}"' if rowspan > 1 else "")
    return f"<th{attrs}>{text}</th>"


def _side_box(items: Sequence[tuple[str, Any, int]] | None) -> str:
    if not items:
        return ""
    rows = []
    for label, val, dec in items:
        formatted = escape(str(val)) if isinstance(val, str) else num(val, dec)
        rows.append(f"<tr><td>{escape(label)}</td><td>{formatted}</td></tr>")
    return '<div class="trasare-side"><table><tbody>' + "".join(rows) + "</tbody></table></div>"


def _table(
    title: str,
    header: str,
    rows: Sequence[Sequence[Any]],
    widths: int,
    decimals_by_col: dict[int, int],
    *,
    badge: tuple[str, str] | None = None,
    footer_html: str = "",
    side_items: Sequence[tuple[str, Any, int]] | None = None,
) -> str:
    badge_html = ""
    if badge is not None:
        badge_html = f'<div class="trasare-badge"><span>{escape(badge[0])}</span><span>{escape(badge[1])}</span></div>'
    parts = [
        STYLE,
        '<div class="trasare-block">',
        '<div class="trasare-main"><div class="trasare-wrap">',
        f'<div class="trasare-top"><div class="trasare-title-text">{escape(title)}</div>{badge_html}</div>',
        '<table class="trasare">',
        "<thead>",
        header,
        "</thead>",
        "<tbody>",
    ]
    for record in rows:
        if len(record) != widths:
            raise ValueError(f"Tabelul {title!r} are {len(record)} valori pe rand in loc de {widths}.")
        parts.append("<tr>")
        for i, value in enumerate(record):
            dec = decimals_by_col.get(i, 4)
            parts.append(f"<td>{num(value, dec)}</td>")
        parts.append("</tr>")
    parts.append("</tbody>")
    if footer_html:
        parts.append(f"<tfoot>{footer_html}</tfoot>")
    parts.append("</table></div></div>")
    parts.append(_side_box(side_items))
    parts.append("</div>")
    return "".join(parts)


def clothoid_table_rows(
    points: list[dict],
    *,
    capat_label: str = "Hi",
    origine_label: str = "Oi",
) -> tuple[float, list[list[Any]]]:
    """Pregateste randurile tabelului clotoidei in ordinea din plansa/S6 (Hi -> Oi)."""
    if not points:
        return 0.0, []
    last = max(points, key=lambda p: p["s_m"])
    A = math.sqrt(last["s_m"] * last["rho_m"])
    ordered = sorted(points, key=lambda p: p["s_m"], reverse=True)
    n_pts = len(ordered)
    rows: list[list[Any]] = []
    for idx, p in enumerate(ordered):
        if idx == 0:
            name = capat_label
        elif idx == n_pts - 1:
            name = origine_label
        else:
            p_num = (n_pts - 1) - idx
            name = f"P{p_num}"
        rho = p["rho_m"]
        rows.append([
            name,
            p["alfa_g"],
            p["r_m"] / A,
            p["r_m"],
            p["phi_g"],
            p["x_m"] / A,
            p["x_m"],
            p["y_m"] / A,
            p["y_m"],
            p["s_m"] / A,
            p["s_m"],
            None if rho is None else rho / A,
            rho,
            p["gamma_g"],
        ])
    return A, rows


def clothoid_html(
    points: list[dict],
    *,
    capat_label: str = "Hi",
    origine_label: str = "Oi",
    heading: str = "Curbă — Clotoidă",
    side_items: Sequence[tuple[str, Any, int]] | None = None,
) -> str:
    if not points:
        return ""
    A, rows = clothoid_table_rows(points, capat_label=capat_label, origine_label=origine_label)
    header = (
        "<tr>"
        + _th("Pichet", rowspan=2)
        + _th("α")
        + _th("Coordonate polare", colspan=3)
        + _th("Coordonate carteziene", colspan=4)
        + _th("Lungime arc clotoidă", colspan=2)
        + _th("Raza de curbură", colspan=2)
        + _th("γ")
        + "</tr><tr>"
        + "".join(_th(v) for v in [
            "(g c cc)", "r₁", "r (m)", "φ (g c cc)",
            "x₁", "x (m)", "y₁", "y (m)",
            "s₁", "s (m)", "ρ₁", "ρ (m)", "(g c cc)",
        ])
        + "</tr>"
    )
    decimals = {1: 4, 2: 4, 3: 2, 4: 4, 5: 4, 6: 2, 7: 4, 8: 2, 9: 4, 10: 2, 11: 4, 12: 2, 13: 4}
    return _table(
        heading,
        header,
        rows,
        14,
        decimals,
        badge=("A =", f"{A:.3f} m"),
        side_items=side_items,
    )


def clc_arc_html(
    points: list[dict],
    *,
    capat_label: str = "Hi",
    origine_label: str = "Oi",
    heading: str = "Curbă — Arc de cerc intermediar",
    side_items: Sequence[tuple[str, Any, int]] | None = None,
) -> str:
    header = (
        "<tr>"
        + _th("Pichet", rowspan=2)
        + _th(f"Coord. pol. față de {escape(capat_label)}", colspan=2)
        + _th(f"Coord. cart. față de {escape(capat_label)}", colspan=2)
        + _th(f"Coord. cart. față de {escape(origine_label)}", colspan=2)
        + _th(f"Coord. pol. față de {escape(origine_label)}", colspan=2)
        + _th("Lungime<br>arc de cerc", rowspan=2)
        + "</tr><tr>"
        + "".join(_th(v) for v in ["φ′ (g c cc)", "r′ (m)", "x′ (m)", "y′ (m)", "x (m)", "y (m)", "φ (g c cc)", "r (m)"])
        + "</tr>"
    )
    rows = [
        [
            p["pichet"],
            p["phi_g"],
            p["r_m"],
            p["x_local_m"],
            p["y_local_m"],
            p["x_global_m"],
            p["y_global_m"],
            p["phi_global_g"],
            p["r_global_m"],
            p["c_m"],
        ]
        for p in points
    ]
    decimals = {1: 4, 2: 2, 3: 2, 4: 2, 5: 2, 6: 2, 7: 4, 8: 2, 9: 2}
    return _table(heading, header, rows, 10, decimals, side_items=side_items)


def simple_arc_html(
    points: list[dict],
    *,
    C_total_m: float | None = None,
    heading: str = "Curbă — Arc de cerc",
    side_items: Sequence[tuple[str, Any, int]] | None = None,
) -> str:
    header = (
        "<tr>"
        + _th("Pichet", rowspan=2)
        + _th("Coordonate polare", colspan=2)
        + _th("Coord. carteziene", colspan=2)
        + _th("Lungime arc de<br>cerc Cᵢ (m)", rowspan=2)
        + "</tr><tr>"
        + "".join(_th(v) for v in ["φ (g c cc)", "rᵢ (m)", "xᵢ (m)", "yᵢ (m)"])
        + "</tr>"
    )
    rows = [
        [p["pichet"], p["phi_g"], p["r_m"], p["x_local_m"], p["y_local_m"], p["c_m"]]
        for p in points
    ]
    footer = ""
    if C_total_m is not None:
        footer = (
            '<tr><td colspan="4" style="border:none;background:transparent;"></td>'
            f"<td>C =</td><td>{C_total_m:.2f}</td></tr>"
        )
    decimals = {1: 4, 2: 2, 3: 2, 4: 2, 5: 2}
    return _table(heading, header, rows, 6, decimals, footer_html=footer, side_items=side_items)


def render_html(
    name: str,
    rows: list[dict],
    mode: str,
    *,
    meta: dict[str, Any] | None = None,
) -> str:
    meta = meta or {}
    if name == "arc_cerc":
        return simple_arc_html(
            rows,
            C_total_m=meta.get("C_total_m"),
            side_items=meta.get("side_items"),
        )
    if name == "arc_central_Oi_0_0":
        return clc_arc_html(
            rows,
            capat_label=meta.get("capat_label", "Hi"),
            origine_label=meta.get("origine_label", "Oi"),
            side_items=meta.get("side_items"),
        )
    return clothoid_html(
        rows,
        capat_label=meta.get("capat_label", "Hi"),
        origine_label=meta.get("origine_label", "Oi"),
        heading=meta.get("heading", "Curbă — Clotoidă"),
        side_items=meta.get("side_items"),
    )
