"""Export DXF nativ (AutoCAD R12 / AC1009, pur Python, fara dependente externe).
Genereaza detaliul de trasare 1:1 in metri (Model Space) impreuna cu tabelele de trasare
desenate alaturi, pe layere separate, gata de deschis in AutoCAD / Civil 3D.
"""
from __future__ import annotations

import math
from typing import Any, Sequence

import clotoida_engine as engine
from table_views import clothoid_table_rows


def _fmt(val: float, digits: int = 2) -> str:
    return f"{val:.{digits}f}"


def _dxf_num(value: Any, digits: int = 4) -> str:
    if value is None:
        return "∞"
    if isinstance(value, (int, float)):
        if math.isinf(value):
            return "∞" if value > 0 else "-∞"
        if math.isnan(value):
            return "-"
        return f"{value:.{digits}f}"
    return str(value)


def _dxf_ascii(text: str) -> str:
    """Codifica textul in ASCII pur cu secvente AutoCAD \\U+XXXX pentru simboluri si diacritice."""
    # Inlocuim indicii Unicode (care pot lipsi in unele fonturi CAD) cu cifre standard
    repl = {
        "₀": "0", "₁": "1", "₂": "2", "₃": "3", "₄": "4",
        "′": "'", "−": "-", "\u2014": "-", "\u2013": "-",
    }
    for k, v in repl.items():
        text = text.replace(k, v)
    out: list[str] = []
    for ch in text:
        code = ord(ch)
        if 32 <= code <= 126:
            out.append(ch)
        elif ch in ("\n", "\r", "\t"):
            out.append(" ")
        else:
            out.append(f"\\U+{code:04X}")
    return "".join(out)


class _DxfBuilder:
    """Constructor minimal AutoCAD R12 (AC1009) cu layere, stil ARIAL si calcul automat EXTMIN/EXTMAX."""

    LAYERS: list[tuple[str, int, str]] = [
        ("0", 7, "CONTINUOUS"),
        ("ALINIAMENT", 1, "CONTINUOUS"),
        ("CLOTOIDA", 1, "CONTINUOUS"),
        ("ARC_CERC", 5, "CONTINUOUS"),
        ("AXE_RAZE", 8, "CONTINUOUS"),
        ("PICHETI", 5, "CONTINUOUS"),
        ("COTE", 7, "CONTINUOUS"),
        ("TEXTE", 7, "CONTINUOUS"),
        ("TABEL_LINII", 7, "CONTINUOUS"),
        ("TABEL_TEXT", 7, "CONTINUOUS"),
    ]

    def __init__(self) -> None:
        self._entities: list[str] = []
        self._xmin = float("inf")
        self._ymin = float("inf")
        self._xmax = float("-inf")
        self._ymax = float("-inf")

    def _track(self, x: float, y: float) -> None:
        if x < self._xmin:
            self._xmin = x
        if x > self._xmax:
            self._xmax = x
        if y < self._ymin:
            self._ymin = y
        if y > self._ymax:
            self._ymax = y

    def _emit(self, pairs: Sequence[tuple[int, Any]]) -> None:
        for code, val in pairs:
            if isinstance(val, float):
                self._entities.append(f"{code}\r\n{val:.6f}")
            else:
                self._entities.append(f"{code}\r\n{val}")

    def add_line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        layer: str,
        *,
        ltype: str | None = None,
        color: int | None = None,
    ) -> None:
        self._track(x1, y1)
        self._track(x2, y2)
        pairs: list[tuple[int, Any]] = [(0, "LINE"), (8, layer)]
        if ltype:
            pairs.append((6, ltype))
        if color is not None:
            pairs.append((62, color))
        pairs.extend([
            (10, float(x1)), (20, float(y1)), (30, 0.0),
            (11, float(x2)), (21, float(y2)), (31, 0.0),
        ])
        self._emit(pairs)

    def add_circle(
        self,
        cx: float,
        cy: float,
        radius: float,
        layer: str,
        *,
        color: int | None = None,
    ) -> None:
        self._track(cx - radius, cy - radius)
        self._track(cx + radius, cy + radius)
        pairs: list[tuple[int, Any]] = [(0, "CIRCLE"), (8, layer)]
        if color is not None:
            pairs.append((62, color))
        pairs.extend([(10, float(cx)), (20, float(cy)), (30, 0.0), (40, float(radius))])
        self._emit(pairs)

    def add_arc(
        self,
        cx: float,
        cy: float,
        radius: float,
        start_deg: float,
        end_deg: float,
        layer: str,
        *,
        color: int | None = None,
    ) -> None:
        s_deg = start_deg % 360.0
        e_deg = end_deg % 360.0
        # Track endpoints + midpoint for extents
        for ang in (s_deg, e_deg):
            r = math.radians(ang)
            self._track(cx + radius * math.cos(r), cy + radius * math.sin(r))
        sweep = (e_deg - s_deg) % 360.0
        mid_r = math.radians((s_deg + 0.5 * sweep) % 360.0)
        self._track(cx + radius * math.cos(mid_r), cy + radius * math.sin(mid_r))
        pairs: list[tuple[int, Any]] = [(0, "ARC"), (8, layer)]
        if color is not None:
            pairs.append((62, color))
        pairs.extend([
            (10, float(cx)), (20, float(cy)), (30, 0.0),
            (40, float(radius)), (50, float(s_deg)), (51, float(e_deg)),
        ])
        self._emit(pairs)

    def add_polyline(
        self,
        points: Sequence[tuple[float, float]],
        layer: str,
        *,
        closed: bool = False,
        color: int | None = None,
    ) -> None:
        if len(points) < 2:
            return
        pairs: list[tuple[int, Any]] = [(0, "POLYLINE"), (8, layer), (66, 1)]
        if color is not None:
            pairs.append((62, color))
        pairs.extend([(10, 0.0), (20, 0.0), (30, 0.0), (70, 1 if closed else 0)])
        self._emit(pairs)
        for x, y in points:
            self._track(x, y)
            self._emit([(0, "VERTEX"), (8, layer), (10, float(x)), (20, float(y)), (30, 0.0)])
        self._emit([(0, "SEQEND"), (8, layer)])

    def add_arrow(
        self,
        tip_x: float,
        tip_y: float,
        dir_rad: float,
        length: float,
        half_width: float,
        layer: str,
        *,
        color: int | None = None,
    ) -> None:
        """Deseneaza o sageata CAD plina (SOLID triunghiular) indreptata spre (tip_x, tip_y)."""
        bx = tip_x - length * math.cos(dir_rad)
        by = tip_y - length * math.sin(dir_rad)
        px = -math.sin(dir_rad) * half_width
        py = math.cos(dir_rad) * half_width
        x2, y2 = bx + px, by + py
        x3, y3 = bx - px, by - py
        self._track(tip_x, tip_y)
        self._track(x2, y2)
        self._track(x3, y3)
        pairs: list[tuple[int, Any]] = [(0, "SOLID"), (8, layer)]
        if color is not None:
            pairs.append((62, color))
        pairs.extend([
            (10, float(tip_x)), (20, float(tip_y)), (30, 0.0),
            (11, float(x2)), (21, float(y2)), (31, 0.0),
            (12, float(x3)), (22, float(y3)), (32, 0.0),
            (13, float(x3)), (23, float(y3)), (33, 0.0),
        ])
        self._emit(pairs)

    def add_text(
        self,
        x: float,
        y: float,
        text: str,
        height: float,
        layer: str,
        *,
        rot_deg: float = 0.0,
        halign: int = 0,
        valign: int = 0,
        color: int | None = None,
        style: str = "ARIAL",
        width_factor: float = 0.85,
    ) -> None:
        """halign: 0=left, 1=center, 2=right; valign: 0=baseline, 1=bottom, 2=middle, 3=top."""
        self._track(x, y)
        encoded = _dxf_ascii(text)
        pairs: list[tuple[int, Any]] = [(0, "TEXT"), (8, layer)]
        if color is not None:
            pairs.append((62, color))
        pairs.extend([
            (7, style),
            (10, float(x)), (20, float(y)), (30, 0.0),
            (40, float(height)),
            (1, encoded),
            (50, float(rot_deg % 360.0)),
            (41, float(width_factor)),
        ])
        if halign != 0 or valign != 0:
            pairs.extend([
                (72, int(halign)),
                (11, float(x)), (21, float(y)), (31, 0.0),
                (73, int(valign)),
            ])
        self._emit(pairs)

    def add_angle_arc(
        self,
        cx: float,
        cy: float,
        radius: float,
        ang1_rad: float,
        ang2_rad: float,
        label: str,
        text_h: float,
        arrow_len: float,
        arrow_hw: float,
        *,
        label_offset: float,
    ) -> None:
        if abs(ang2_rad - ang1_rad) < 1e-4 or radius <= 1e-5:
            return
        a_start = min(ang1_rad, ang2_rad)
        a_end = max(ang1_rad, ang2_rad)
        self.add_arc(cx, cy, radius, math.degrees(a_start), math.degrees(a_end), "COTE")
        # Sageti tangente la capetele arcului
        x1, y1 = cx + radius * math.cos(a_start), cy + radius * math.sin(a_start)
        x2, y2 = cx + radius * math.cos(a_end), cy + radius * math.sin(a_end)
        self.add_arrow(x1, y1, a_start - math.pi / 2.0, arrow_len, arrow_hw, "COTE")
        self.add_arrow(x2, y2, a_end + math.pi / 2.0, arrow_len, arrow_hw, "COTE")
        mid = 0.5 * (a_start + a_end)
        lx = cx + (radius + label_offset) * math.cos(mid)
        ly = cy + (radius + label_offset) * math.sin(mid)
        halign = 1
        if math.cos(mid) > 0.45:
            halign = 0
        elif math.cos(mid) < -0.45:
            halign = 2
        self.add_text(lx, ly, label, text_h, "TEXTE", halign=halign, valign=2)

    def add_rect(self, x1: float, y1: float, x2: float, y2: float, layer: str) -> None:
        self.add_line(x1, y1, x2, y1, layer)
        self.add_line(x2, y1, x2, y2, layer)
        self.add_line(x2, y2, x1, y2, layer)
        self.add_line(x1, y2, x1, y1, layer)

    def to_bytes(self) -> bytes:
        xmin = 0.0 if not math.isfinite(self._xmin) else self._xmin - 2.0
        ymin = 0.0 if not math.isfinite(self._ymin) else self._ymin - 2.0
        xmax = 100.0 if not math.isfinite(self._xmax) else self._xmax + 2.0
        ymax = 100.0 if not math.isfinite(self._ymax) else self._ymax + 2.0

        parts: list[str] = []

        def emit_raw(pairs: Sequence[tuple[int, Any]]) -> None:
            for code, val in pairs:
                if isinstance(val, float):
                    parts.append(f"{code}\r\n{val:.6f}")
                else:
                    parts.append(f"{code}\r\n{val}")

        # HEADER
        emit_raw([
            (0, "SECTION"), (2, "HEADER"),
            (9, "$ACADVER"), (1, "AC1009"),
            (9, "$MEASUREMENT"), (70, 1),
            (9, "$LUNITS"), (70, 2),
            (9, "$LUPREC"), (70, 4),
            (9, "$EXTMIN"), (10, xmin), (20, ymin), (30, 0.0),
            (9, "$EXTMAX"), (10, xmax), (20, ymax), (30, 0.0),
            (0, "ENDSEC"),
        ])

        # TABLES
        emit_raw([
            (0, "SECTION"), (2, "TABLES"),
            # LTYPE
            (0, "TABLE"), (2, "LTYPE"), (70, 2),
            (0, "LTYPE"), (2, "CONTINUOUS"), (70, 0), (3, "Solid line"), (72, 65), (73, 0), (40, 0.0),
            (0, "LTYPE"), (2, "DASHED"), (70, 0), (3, "Dashed __ __ __"), (72, 65), (73, 2), (40, 0.9),
            (49, 0.6), (49, -0.3),
            (0, "ENDTAB"),
            # LAYER
            (0, "TABLE"), (2, "LAYER"), (70, len(self.LAYERS)),
        ])
        for name, color, ltype in self.LAYERS:
            emit_raw([(0, "LAYER"), (2, name), (70, 0), (62, color), (6, ltype)])
        emit_raw([
            (0, "ENDTAB"),
            # STYLE
            (0, "TABLE"), (2, "STYLE"), (70, 2),
            (0, "STYLE"), (2, "STANDARD"), (70, 0), (40, 0.0), (41, 1.0), (50, 0.0), (71, 0), (42, 0.4), (3, "txt"), (4, ""),
            (0, "STYLE"), (2, "ARIAL"), (70, 0), (40, 0.0), (41, 0.85), (50, 0.0), (71, 0), (42, 0.4), (3, "arial.ttf"), (4, ""),
            (0, "ENDTAB"),
            (0, "ENDSEC"),
        ])

        # BLOCKS (empty)
        emit_raw([(0, "SECTION"), (2, "BLOCKS"), (0, "ENDSEC")])

        # ENTITIES
        emit_raw([(0, "SECTION"), (2, "ENTITIES")])
        parts.extend(self._entities)
        emit_raw([(0, "ENDSEC"), (0, "EOF")])

        return ("\r\n".join(parts) + "\r\n").encode("ascii")


def _draw_table_cell(
    dxf: _DxfBuilder,
    x1: float,
    y_top: float,
    x2: float,
    y_bot: float,
    text: str,
    text_h: float,
    *,
    halign: int = 1,
    pad_x: float = 0.0,
) -> None:
    dxf.add_rect(x1, y_bot, x2, y_top, "TABEL_LINII")
    if text:
        lines = text.split("\n")
        if halign == 1:
            tx = 0.5 * (x1 + x2)
        elif halign == 2:
            tx = x2 - pad_x
        else:
            tx = x1 + pad_x
        cy = 0.5 * (y_top + y_bot)
        if len(lines) == 1:
            dxf.add_text(tx, cy, lines[0], text_h, "TABEL_TEXT", halign=halign, valign=2)
        else:
            line_gap = text_h * 1.35
            start_y = cy + 0.5 * (len(lines) - 1) * line_gap
            for idx, ln in enumerate(lines):
                dxf.add_text(tx, start_y - idx * line_gap, ln, text_h * 0.92, "TABEL_TEXT", halign=halign, valign=2)


def _draw_side_box_dxf(
    dxf: _DxfBuilder,
    x0: float,
    y_top: float,
    items: Sequence[tuple[str, Any, int]],
    mm: float,
) -> tuple[float, float]:
    """Deseneaza caseta laterala de parametri. Returneaza (x_right, y_bottom)."""
    w_lbl = 22.0 * mm
    w_val = 16.0 * mm
    rh = 4.8 * mm
    th = 1.75 * mm
    pad = 1.2 * mm
    y = y_top
    for label, val, dec in items:
        v_str = str(val) if isinstance(val, str) else _dxf_num(val, dec)
        _draw_table_cell(dxf, x0, y, x0 + w_lbl, y - rh, label, th, halign=2, pad_x=pad)
        _draw_table_cell(dxf, x0 + w_lbl, y, x0 + w_lbl + w_val, y - rh, v_str, th, halign=2, pad_x=pad)
        y -= rh
    return x0 + w_lbl + w_val, y


def _draw_clothoid_table_dxf(
    dxf: _DxfBuilder,
    x0: float,
    y_top: float,
    points: list[dict],
    mm: float,
    *,
    title: str = "Curba - Clotoida",
    capat_label: str = "Hi",
    origine_label: str = "Oi",
) -> tuple[float, float]:
    """Deseneaza tabelul clotoidei (14 coloane) cu caseta A = ... . Returneaza (x_right, y_bottom)."""
    A, rows = clothoid_table_rows(points, capat_label=capat_label, origine_label=origine_label)
    col_w_mm = [11.5, 15.5, 12.5, 13.0, 16.0, 12.5, 13.0, 12.5, 13.0, 12.5, 13.0, 12.5, 13.5, 16.0]
    col_w = [w * mm for w in col_w_mm]
    xs = [x0]
    for w in col_w:
        xs.append(xs[-1] + w)
    total_w = xs[-1] - x0

    title_h = 5.5 * mm
    h1 = 5.8 * mm
    h2 = 5.2 * mm
    rh = 4.8 * mm
    th_title = 2.6 * mm
    th_hdr = 1.8 * mm
    th_cell = 1.75 * mm
    pad = 1.0 * mm

    # Titlu + caseta A = ...
    dxf.add_text(x0, y_top - 0.5 * title_h, title, th_title, "TABEL_TEXT", halign=0, valign=2)
    _draw_table_cell(dxf, xs[12], y_top, xs[13], y_top - title_h, "A =", th_hdr, halign=2, pad_x=pad)
    _draw_table_cell(dxf, xs[13], y_top, xs[14], y_top - title_h, f"{A:.3f}", th_hdr, halign=1)

    y_h1 = y_top - title_h - 1.5 * mm
    y_h2 = y_h1 - h1
    y_data = y_h2 - h2

    # Antet grupuri (rand 1 & celule combinate vertical)
    _draw_table_cell(dxf, xs[0], y_h1, xs[1], y_data, "Pichet", th_hdr)
    _draw_table_cell(dxf, xs[1], y_h1, xs[2], y_h2, "α", th_hdr)
    _draw_table_cell(dxf, xs[2], y_h1, xs[5], y_h2, "Coordonate polare", th_hdr)
    _draw_table_cell(dxf, xs[5], y_h1, xs[9], y_h2, "Coordonate carteziene", th_hdr)
    _draw_table_cell(dxf, xs[9], y_h1, xs[11], y_h2, "Lungime arc clotoida", th_hdr)
    _draw_table_cell(dxf, xs[11], y_h1, xs[13], y_h2, "Raza de curbura", th_hdr)
    _draw_table_cell(dxf, xs[13], y_h1, xs[14], y_h2, "γ", th_hdr)

    sub_labels = [
        "(g c cc)", "r1", "r(m)", "φ(g c cc)",
        "x1", "x(m)", "y1", "y(m)",
        "s1", "s(m)", "ρ1", "ρ(m)", "(g c cc)",
    ]
    for idx, lbl in enumerate(sub_labels, start=1):
        _draw_table_cell(dxf, xs[idx], y_h2, xs[idx + 1], y_data, lbl, th_hdr * 0.92)

    decimals = {1: 4, 2: 4, 3: 2, 4: 4, 5: 4, 6: 2, 7: 4, 8: 2, 9: 4, 10: 2, 11: 4, 12: 2, 13: 4}
    y = y_data
    for rec in rows:
        for col_idx, val in enumerate(rec):
            txt = str(val) if col_idx == 0 else _dxf_num(val, decimals.get(col_idx, 4))
            _draw_table_cell(dxf, xs[col_idx], y, xs[col_idx + 1], y - rh, txt, th_cell)
        y -= rh

    return x0 + total_w, y


def _draw_clc_arc_table_dxf(
    dxf: _DxfBuilder,
    x0: float,
    y_top: float,
    points: list[dict],
    mm: float,
    *,
    title: str = "Curba - Arc de cerc intermediar",
    capat_label: str = "Hi",
    origine_label: str = "Oi",
    side_items: Sequence[tuple[str, Any, int]] | None = None,
) -> tuple[float, float]:
    col_w_mm = [11.5, 16.5, 13.0, 13.0, 13.0, 13.5, 13.5, 16.5, 13.5, 16.0]
    col_w = [w * mm for w in col_w_mm]
    xs = [x0]
    for w in col_w:
        xs.append(xs[-1] + w)

    title_h = 5.2 * mm
    h1 = 6.2 * mm
    h2 = 5.2 * mm
    rh = 4.8 * mm
    th_title = 2.4 * mm
    th_hdr = 1.75 * mm
    th_cell = 1.75 * mm

    dxf.add_text(x0, y_top - 0.5 * title_h, title, th_title, "TABEL_TEXT", halign=0, valign=2)

    y_h1 = y_top - title_h - 1.2 * mm
    y_h2 = y_h1 - h1
    y_data = y_h2 - h2

    _draw_table_cell(dxf, xs[0], y_h1, xs[1], y_data, "Pichet", th_hdr)
    _draw_table_cell(dxf, xs[1], y_h1, xs[3], y_h2, f"Coord. pol. fata de {capat_label}", th_hdr * 0.92)
    _draw_table_cell(dxf, xs[3], y_h1, xs[5], y_h2, f"Coord. cart. fata de {capat_label}", th_hdr * 0.92)
    _draw_table_cell(dxf, xs[5], y_h1, xs[7], y_h2, f"Coord. cart. fata de {origine_label}", th_hdr * 0.92)
    _draw_table_cell(dxf, xs[7], y_h1, xs[9], y_h2, f"Coord. pol. fata de {origine_label}", th_hdr * 0.92)
    _draw_table_cell(dxf, xs[9], y_h1, xs[10], y_data, "Lungime\narc de cerc", th_hdr * 0.9)

    sub_labels = ["φ'(g c cc)", "r'(m)", "x'(m)", "y'(m)", "x(m)", "y(m)", "φ(g c cc)", "r(m)"]
    for idx, lbl in enumerate(sub_labels, start=1):
        _draw_table_cell(dxf, xs[idx], y_h2, xs[idx + 1], y_data, lbl, th_hdr * 0.92)

    decimals = {1: 4, 2: 2, 3: 2, 4: 2, 5: 2, 6: 2, 7: 4, 8: 2, 9: 2}
    y = y_data
    for p in points:
        vals = [
            p["pichet"], p["phi_g"], p["r_m"],
            p["x_local_m"], p["y_local_m"],
            p["x_global_m"], p["y_global_m"],
            p["phi_global_g"], p["r_global_m"], p["c_m"],
        ]
        for col_idx, val in enumerate(vals):
            txt = str(val) if col_idx == 0 else _dxf_num(val, decimals.get(col_idx, 4))
            _draw_table_cell(dxf, xs[col_idx], y, xs[col_idx + 1], y - rh, txt, th_cell)
        y -= rh

    x_right = xs[-1]
    y_bot = y
    if side_items:
        sx, sy = _draw_side_box_dxf(dxf, xs[-1] + 8.0 * mm, y_h1, side_items, mm)
        x_right = max(x_right, sx)
        y_bot = min(y_bot, sy)
    return x_right, y_bot


def _draw_simple_arc_table_dxf(
    dxf: _DxfBuilder,
    x0: float,
    y_top: float,
    points: list[dict],
    mm: float,
    *,
    C_total_m: float | None = None,
    title: str = "Curba - Arc de cerc",
    side_items: Sequence[tuple[str, Any, int]] | None = None,
) -> tuple[float, float]:
    col_w_mm = [13.0, 18.0, 15.0, 15.0, 15.0, 20.0]
    col_w = [w * mm for w in col_w_mm]
    xs = [x0]
    for w in col_w:
        xs.append(xs[-1] + w)

    title_h = 5.5 * mm
    h1 = 6.0 * mm
    h2 = 5.2 * mm
    rh = 4.8 * mm
    th_title = 2.6 * mm
    th_hdr = 1.8 * mm
    th_cell = 1.75 * mm
    pad = 1.2 * mm

    dxf.add_text(x0, y_top - 0.5 * title_h, title, th_title, "TABEL_TEXT", halign=0, valign=2)

    y_h1 = y_top - title_h - 1.5 * mm
    y_h2 = y_h1 - h1
    y_data = y_h2 - h2

    _draw_table_cell(dxf, xs[0], y_h1, xs[1], y_data, "Pichet", th_hdr)
    _draw_table_cell(dxf, xs[1], y_h1, xs[3], y_h2, "Coordonate polare", th_hdr)
    _draw_table_cell(dxf, xs[3], y_h1, xs[5], y_h2, "Coord. carteziene", th_hdr)
    _draw_table_cell(dxf, xs[5], y_h1, xs[6], y_data, "Lungime arc de\ncerc Ci (m)", th_hdr * 0.9)

    for idx, lbl in enumerate(["φ(g c cc)", "ri(m)", "xi(m)", "yi(m)"], start=1):
        _draw_table_cell(dxf, xs[idx], y_h2, xs[idx + 1], y_data, lbl, th_hdr * 0.92)

    decimals = {1: 4, 2: 2, 3: 2, 4: 2, 5: 2}
    y = y_data
    for p in points:
        vals = [p["pichet"], p["phi_g"], p["r_m"], p["x_local_m"], p["y_local_m"], p["c_m"]]
        for col_idx, val in enumerate(vals):
            txt = str(val) if col_idx == 0 else _dxf_num(val, decimals.get(col_idx, 4))
            _draw_table_cell(dxf, xs[col_idx], y, xs[col_idx + 1], y - rh, txt, th_cell)
        y -= rh

    if C_total_m is not None:
        _draw_table_cell(dxf, xs[4], y, xs[5], y - rh, "C =", th_hdr, halign=2, pad_x=pad)
        _draw_table_cell(dxf, xs[5], y, xs[6], y - rh, f"{C_total_m:.2f}", th_hdr)
        y -= rh

    x_right = xs[-1]
    y_bot = y
    if side_items:
        sx, sy = _draw_side_box_dxf(dxf, xs[-1] + 8.0 * mm, y_h1, side_items, mm)
        x_right = max(x_right, sx)
        y_bot = min(y_bot, sy)
    return x_right, y_bot


def build_dxf_bytes(
    mode: str,
    summary: dict[str, Any],
    tables: dict[str, list[dict]],
    meta_by_table: dict[str, dict[str, Any]] | None = None,
    *,
    scale_denom: int = 200,
    capat_label: str = "Hi",
    origine_label: str = "Oi",
) -> bytes:
    """Genereaza fisierul DXF (Model Space 1:1 in metri) cu detaliul grafic + tabelele alaturi."""
    meta_by_table = meta_by_table or {}
    mm = float(scale_denom) / 1000.0  # 1 mm pe hartie in metri reali (ex. 0.20 m la 1:200)
    dxf = _DxfBuilder()

    is_arc_only = "arc_cerc" in tables
    is_clc = "clotoida_intrare" in tables and "arc_central_Oi_0_0" in tables
    is_clothoid_only = "clotoida" in tables
    origin_tag = "Ti" if is_arc_only else origine_label

    clothoid_curve: list[tuple[float, float]] = []
    arc_spec: tuple[float, float, float, float, float] | None = None  # (cx, cy, R, start_deg, end_deg)
    pickets: list[dict[str, Any]] = []
    # (x_m, dim_lbl, y_m_or_None, y_lbl_or_None, is_key)
    dim_entries: list[tuple[float, str, float | None, str | None, bool]] = []

    R_m = 0.0
    delta_g: float | None = None
    delta_arc_g: float | None = None
    T_total_m: float | None = None
    alfa0_g: float | None = None
    x0_m: float | None = None
    y0_m: float | None = None
    r0_m: float | None = None
    phi0_g: float | None = None
    gamma0_g: float | None = None
    k_m: float | None = None
    p_m: float | None = None
    b_m: float | None = None
    n_m: float | None = None
    end_arc_pt: tuple[float, float] | None = None
    end_arc_r: float | None = None
    end_arc_phi_g: float | None = None
    title = "Detaliu de trasare"

    if is_arc_only:
        R_m = float(summary["R_m"])
        delta_g = float(summary["delta_g"])
        rows = tables["arc_cerc"]
        beta_max_g = max(float(p["beta_g"]) for p in rows)
        beta_max_deg = engine.gon_to_deg(beta_max_g)
        arc_spec = (0.0, R_m, R_m, 270.0, (270.0 + beta_max_deg) % 360.0)
        if delta_g < 185.0 and abs(beta_max_g - delta_g / 2.0) < 1e-6:
            T_total_m = float(summary["tangenta_T_m"])
        for p in rows:
            x = float(p["x_local_m"])
            y = abs(float(p["y_local_m"]))
            lbl = str(p["pichet"])
            pickets.append({"x": x, "y": y, "label": lbl, "key": lbl in {"Ti", "B", "Te"}})
            if x > 1e-6:
                dim_entries.append((x, _fmt(x, 2), y, _fmt(y, 2), lbl in {"B", "Te"}))
        last_p = rows[-1]
        end_arc_pt = (float(last_p["x_local_m"]), abs(float(last_p["y_local_m"])))
        end_arc_r = float(last_p["r_m"])
        end_arc_phi_g = float(last_p["phi_g"])
        title = f"Detaliu de trasare - Arc de cerc (R = {_fmt(R_m, 2)} m, αc = {_fmt(delta_g, 4)}g)"

    elif is_clc:
        geom = summary["geometrie_CLC"]
        real = summary["clotoida_reala"]
        R_m = float(real["R_m"])
        L_m = float(real["L_m"])
        delta_g = float(geom["delta_total_g"])
        delta_arc_g = float(geom["delta_arc_central_g"])

        hi_row = max(tables["clotoida_intrare"], key=lambda p: float(p["s_m"]))
        s_hi_actual = float(hi_row["s_m"])
        alfa0_g = float(hi_row["alfa_g"])
        x0_m = float(hi_row["x_m"])
        y0_m = float(hi_row["y_m"])
        r0_m = float(hi_row["r_m"])
        phi0_g = float(hi_row["phi_g"])
        gamma0_g = float(hi_row["gamma_g"])
        a0_rad = engine.gon_to_rad(alfa0_g)
        k_m = x0_m - R_m * math.sin(a0_rad)
        p_m = y0_m - R_m * (1.0 - math.cos(a0_rad))
        b_m = (y0_m / math.cos(a0_rad)) if math.cos(a0_rad) > 0.1 else None
        n_m = (x0_m + y0_m * math.tan(a0_rad)) if math.cos(a0_rad) > 0.1 else None
        if geom.get("T_total_m") is not None and delta_g < 185.0:
            T_total_m = float(geom["T_total_m"])

        A_actual = engine.modul_clotoida(R_m, L_m)
        clothoid_curve = [
            (engine.punct_clotoida(s_hi_actual * i / 80, A_actual).x_m,
             engine.punct_clotoida(s_hi_actual * i / 80, A_actual).y_m)
            for i in range(81)
        ]

        arc_rows = tables["arc_central_Oi_0_0"]
        beta_max_g = max(float(p["beta_g"]) for p in arc_rows)
        start_arc_deg = (270.0 + engine.gon_to_deg(alfa0_g)) % 360.0
        end_arc_deg = (start_arc_deg + engine.gon_to_deg(beta_max_g)) % 360.0
        arc_spec = (k_m, R_m + p_m, R_m, start_arc_deg, end_arc_deg)

        _, cl_rows_desc = clothoid_table_rows(
            tables["clotoida_intrare"], capat_label=capat_label, origine_label=origine_label
        )
        cl_dims: list[tuple[float, str, float | None, str | None, bool]] = []
        for rec in reversed(cl_rows_desc):
            lbl = str(rec[0])
            x = float(rec[6])
            y = float(rec[8])
            pickets.append({"x": x, "y": y, "label": lbl, "key": lbl in {origine_label, capat_label}})
            if x > 1e-6:
                is_hi = lbl == capat_label
                cl_dims.append((x, f"x0 = {_fmt(x, 2)}" if is_hi else _fmt(x, 2), y, f"y0 = {_fmt(y, 2)}" if is_hi else _fmt(y, 2), is_hi))
        if k_m > 1e-6:
            cl_dims.append((k_m, f"x'0 = {_fmt(k_m, 2)}", None, None, True))
        cl_dims.sort(key=lambda d: (d[0], 0 if d[2] is not None else 1))
        dim_entries.extend(cl_dims)

        # Pastram ordinea naturala a pichetilor pe arcul intermediar (nu sortam dupa x pentru curbe intoarse)
        for p in arc_rows[1:]:
            lbl = str(p["pichet"])
            x = float(p["x_global_m"])
            y = abs(float(p["y_global_m"]))
            pickets.append({"x": x, "y": y, "label": lbl, "key": lbl in {"B", "He", "Se"}})
            dim_entries.append((x, _fmt(x, 2), y, _fmt(y, 2), lbl in {"B", "He", "Se"}))

        last_arc = arc_rows[-1]
        end_arc_pt = (float(last_arc["x_global_m"]), abs(float(last_arc["y_global_m"])))
        title = f"Detaliu de trasare - CLC (R = {_fmt(R_m, 2)} m, L = {_fmt(L_m, 2)} m, αc = {_fmt(delta_g, 4)}g)"

    elif is_clothoid_only:
        real = summary["clotoida_reala"]
        R_m = float(real["R_m"])
        L_m = float(real["L_m"])
        hi_row = max(tables["clotoida"], key=lambda p: float(p["s_m"]))
        s_hi_actual = float(hi_row["s_m"])
        alfa0_g = float(hi_row["alfa_g"])
        x0_m = float(hi_row["x_m"])
        y0_m = float(hi_row["y_m"])
        r0_m = float(hi_row["r_m"])
        phi0_g = float(hi_row["phi_g"])
        gamma0_g = float(hi_row["gamma_g"])
        a0_rad = engine.gon_to_rad(alfa0_g)
        k_m = x0_m - R_m * math.sin(a0_rad)
        p_m = y0_m - R_m * (1.0 - math.cos(a0_rad))
        b_m = (y0_m / math.cos(a0_rad)) if math.cos(a0_rad) > 0.1 else None
        n_m = (x0_m + y0_m * math.tan(a0_rad)) if math.cos(a0_rad) > 0.1 else None

        geom_cc = summary.get("geometrie_CC")
        if geom_cc is not None:
            delta_g = float(geom_cc["delta_total_g"])
            if delta_g < 185.0 and geom_cc.get("T_total_m") is not None:
                T_total_m = float(geom_cc["T_total_m"])

        A_actual = engine.modul_clotoida(R_m, L_m)
        clothoid_curve = [
            (engine.punct_clotoida(s_hi_actual * i / 80, A_actual).x_m,
             engine.punct_clotoida(s_hi_actual * i / 80, A_actual).y_m)
            for i in range(81)
        ]
        _, cl_rows_desc = clothoid_table_rows(
            tables["clotoida"], capat_label=capat_label, origine_label=origine_label
        )
        for rec in reversed(cl_rows_desc):
            lbl = str(rec[0])
            x = float(rec[6])
            y = float(rec[8])
            pickets.append({"x": x, "y": y, "label": lbl, "key": lbl in {origine_label, capat_label}})
            if x > 1e-6:
                is_hi = lbl == capat_label
                dim_entries.append((x, f"x0 = {_fmt(x, 2)}" if is_hi else _fmt(x, 2), y, f"y0 = {_fmt(y, 2)}" if is_hi else _fmt(y, 2), is_hi))
        if k_m > 1e-6:
            dim_entries.append((k_m, f"x'0 = {_fmt(k_m, 2)}", None, None, True))
        dim_entries.sort(key=lambda d: (d[0], 0 if d[2] is not None else 1))
        if geom_cc is not None:
            title = f"Detaliu de trasare - CC (R = {_fmt(R_m, 2)} m, L = {_fmt(L_m, 2)} m, U = {_fmt(geom_cc['U_g'], 4)}g)"
        else:
            title = f"Detaliu de trasare - Clotoida (R = {_fmt(R_m, 2)} m, L = {_fmt(L_m, 2)} m)"

    # Determinam extinderile geometrice
    wx_curve_max = max((pk["x"] for pk in pickets), default=10.0)
    wy_curve_max = max((pk["y"] for pk in pickets), default=5.0)
    show_vertex_V = (
        T_total_m is not None
        and delta_g is not None
        and delta_g < 185.0
        and T_total_m <= max(2.2 * wx_curve_max, wx_curve_max + 25.0)
    )
    if show_vertex_V and T_total_m is not None:
        v_tag = "TiV" if is_arc_only else f"{origine_label}V"
        dim_entries.append((T_total_m, f"{v_tag} = {_fmt(T_total_m, 2)}", None, None, True))

    center_pt: tuple[float, float] | None = None
    if (is_clc or is_clothoid_only) and k_m is not None and p_m is not None:
        center_pt = (k_m, R_m + p_m)
    elif is_arc_only:
        center_pt = (0.0, R_m)

    show_full_center = (
        center_pt is not None
        and ((delta_g is not None and delta_g >= 185.0) or (center_pt[1] <= 1.35 * max(wy_curve_max, 1e-6)))
    )

    detail_xmax = max(wx_curve_max, T_total_m if (show_vertex_V and T_total_m is not None) else 0.0)
    detail_ymax = wy_curve_max
    if show_full_center and center_pt is not None:
        detail_ymax = max(detail_ymax, center_pt[1])

    # Dimensiuni adnotari proportionale cu scara DXF (1:200 => mm = 0.20 m)
    th_title = 4.6 * mm
    th_sub = 3.0 * mm
    th_txt = 1.9 * mm
    th_dim = 1.85 * mm
    th_pk = 1.75 * mm
    arr_len = 2.2 * mm
    arr_hw = 0.55 * mm
    pk_r = 0.85 * mm
    row_h = 4.6 * mm

    # Titlu + scara deasupra detaliului
    y_top_axis = max(detail_ymax + 12.0 * mm, 24.0 * mm)
    title_x = 0.5 * detail_xmax
    dxf.add_text(title_x, y_top_axis + 9.0 * mm, title, th_title, "TEXTE", halign=1, valign=2)
    dxf.add_text(title_x, y_top_axis + 3.2 * mm, f"Scara 1:{scale_denom} (Model Space 1:1 in metri)", th_sub, "TEXTE", halign=1, valign=2)

    # Aliniament (stanga originii) + axe X / Y
    x_left = -16.0 * mm
    x_right = detail_xmax + (22.0 * mm if show_vertex_V else 16.0 * mm)
    dxf.add_line(x_left, 0.0, 0.0, 0.0, "ALINIAMENT")
    dxf.add_text(-1.2 * mm, 1.2 * mm, "Aliniament", th_txt, "TEXTE", halign=2, valign=1)

    dxf.add_line(0.0, 0.0, x_right, 0.0, "AXE_RAZE")
    dxf.add_arrow(x_right, 0.0, 0.0, arr_len * 1.15, arr_hw * 1.15, "AXE_RAZE")
    dxf.add_text(x_right + 1.5 * mm, 0.0, "x", th_txt * 1.1, "TEXTE", halign=0, valign=2)

    dxf.add_line(0.0, 0.0, 0.0, y_top_axis, "AXE_RAZE")
    dxf.add_arrow(0.0, y_top_axis, math.pi / 2.0, arr_len * 1.15, arr_hw * 1.15, "AXE_RAZE")
    dxf.add_text(-1.5 * mm, y_top_axis - 1.0 * mm, "y", th_txt * 1.1, "TEXTE", halign=2, valign=2)
    dxf.add_text(-1.2 * mm, -2.4 * mm, origin_tag, th_txt * 1.05, "PICHETI", halign=2, valign=2)

    # Elemente geometrice (R+Delta, R, b, r0, phi0, alfa0, gamma, V, V')
    if (is_clc or is_clothoid_only) and k_m is not None and p_m is not None and x0_m is not None and y0_m is not None and alfa0_g is not None:
        a0_rad = engine.gon_to_rad(alfa0_g)
        dxf.add_text(k_m - 1.0 * mm, -2.4 * mm, "Ti", th_txt, "PICHETI", halign=2, valign=2)

        if show_full_center and center_pt is not None:
            ocx, ocy = center_pt
            dxf.add_line(k_m, 0.0, ocx, ocy, "AXE_RAZE")
            dxf.add_text(k_m + 2.2 * mm, 0.5 * ocy, f"R + Δ = {_fmt(R_m + p_m, 2)} m", th_txt, "TEXTE", rot_deg=270.0, halign=1, valign=2)
            dxf.add_line(ocx, ocy, x0_m, y0_m, "AXE_RAZE")
            ang_r = math.degrees(math.atan2(y0_m - ocy, x0_m - ocx))
            if ang_r > 90.0 or ang_r < -90.0:
                ang_r += 180.0
            dxf.add_text(0.5 * (ocx + x0_m) + 1.8 * mm, 0.5 * (ocy + y0_m) + 1.0 * mm, f"R = {_fmt(R_m, 2)} m", th_txt, "TEXTE", rot_deg=ang_r, halign=1, valign=2)
            if end_arc_pt is not None:
                bx, by = end_arc_pt
                dxf.add_line(ocx, ocy, bx, by, "AXE_RAZE")
                ang_b = math.degrees(math.atan2(by - ocy, bx - ocx))
                if ang_b > 90.0 or ang_b < -90.0:
                    ang_b += 180.0
                dxf.add_text(0.5 * (ocx + bx), 0.5 * (ocy + by) + 1.8 * mm, f"R = {_fmt(R_m, 2)} m", th_txt, "TEXTE", rot_deg=ang_b, halign=1, valign=1)
        else:
            top_rd = max(detail_ymax * 0.72, 18.0 * mm)
            dxf.add_line(k_m, 0.0, k_m, top_rd, "AXE_RAZE", ltype="DASHED")
            dxf.add_text(k_m + 2.0 * mm, 0.55 * top_rd, f"R + Δ = {_fmt(R_m + p_m, 2)} m", th_txt, "TEXTE", rot_deg=270.0, halign=1, valign=2)
            ray_len = min(max(detail_ymax * 0.55, 16.0 * mm), 32.0 * mm)
            rx_end = x0_m - math.sin(a0_rad) * ray_len
            ry_end = y0_m + math.cos(a0_rad) * ray_len
            dxf.add_line(x0_m, y0_m, rx_end, ry_end, "AXE_RAZE")
            dxf.add_arrow(rx_end, ry_end, a0_rad + math.pi / 2.0, arr_len, arr_hw, "AXE_RAZE")
            ang_r = math.degrees(math.atan2(ry_end - y0_m, rx_end - x0_m))
            if ang_r > 90.0 or ang_r < -90.0:
                ang_r += 180.0
            dxf.add_text(0.5 * (x0_m + rx_end) + 2.0 * mm, 0.5 * (y0_m + ry_end), f"R = {_fmt(R_m, 2)} m", th_txt, "TEXTE", rot_deg=ang_r, halign=1, valign=2)

        if b_m is not None and n_m is not None and n_m <= detail_xmax * 1.15:
            dxf.add_line(x0_m, y0_m, n_m, 0.0, "AXE_RAZE")
            ang_b2 = math.degrees(math.atan2(-y0_m, n_m - x0_m))
            dxf.add_text(0.5 * (x0_m + n_m) + 1.8 * mm, 0.5 * y0_m, f"b = {_fmt(b_m, 2)} m", th_txt * 0.92, "TEXTE", rot_deg=ang_b2, halign=1, valign=2)

        # Coarda polara r0 + phi0
        dxf.add_line(0.0, 0.0, x0_m, y0_m, "COTE")
        if r0_m is not None and phi0_g is not None:
            ang_c = math.degrees(math.atan2(y0_m, x0_m))
            dxf.add_text(0.45 * x0_m, 0.45 * y0_m + 1.6 * mm, f"r0 = {_fmt(r0_m, 2)} m", th_txt, "TEXTE", rot_deg=ang_c, halign=1, valign=1)
            phi_rad = engine.gon_to_rad(phi0_g)
            r_arc_phi = min(0.56 * r0_m, max(0.38 * r0_m, 18.0 * mm))
            if r_arc_phi > 5.0 * mm:
                dxf.add_angle_arc(0.0, 0.0, r_arc_phi, 0.0, phi_rad, f"φ0 = {_fmt(phi0_g, 4)}g", th_txt * 0.92, arr_len * 0.8, arr_hw * 0.8, label_offset=2.0 * mm)

        # Tangenta la Hi -> alfa0
        if math.tan(a0_rad) > 1e-5:
            x_tan = x0_m - y0_m / math.tan(a0_rad)
            dxf.add_line(x_tan, 0.0, x0_m, y0_m, "AXE_RAZE")
            tan_len = math.hypot(x0_m - x_tan, y0_m)
            if tan_len > 6.0 * mm:
                dxf.add_angle_arc(x_tan, 0.0, min(0.45 * tan_len, 14.0 * mm), 0.0, a0_rad, f"α0 = {_fmt(alfa0_g, 4)}g", th_txt * 0.92, arr_len * 0.8, arr_hw * 0.8, label_offset=2.0 * mm)

        # Unghi gamma la Hi
        if gamma0_g is not None and phi0_g is not None:
            ang_norm = math.pi / 2.0 + a0_rad
            ang_chord_back = math.pi + engine.gon_to_rad(phi0_g)
            dxf.add_angle_arc(x0_m, y0_m, 9.0 * mm, ang_norm, ang_chord_back, f"γ = {_fmt(gamma0_g, 2)}g", th_txt * 0.9, arr_len * 0.75, arr_hw * 0.75, label_offset=2.2 * mm)

        # Varf V si V' (viraj standard)
        if show_vertex_V and T_total_m is not None and delta_g is not None:
            vx = T_total_m
            dxf.add_circle(vx, 0.0, 1.3 * mm, "PICHETI")
            dxf.add_circle(vx, 0.0, 0.45 * mm, "PICHETI")
            dxf.add_text(vx + 2.0 * mm, -2.6 * mm, "V", th_txt * 1.1, "PICHETI", halign=0, valign=2)

            b_ref = end_arc_pt if end_arc_pt is not None else (x0_m, y0_m)
            dx_vb, dy_vb = b_ref[0] - vx, b_ref[1]
            len_vb = math.hypot(dx_vb, dy_vb)
            if len_vb > 1e-4:
                ext = 12.0 * mm
                dxf.add_line(vx, 0.0, b_ref[0] + dx_vb / len_vb * ext, b_ref[1] + dy_vb / len_vb * ext, "AXE_RAZE")
                if not show_full_center and end_arc_pt is not None:
                    dxf.add_text(b_ref[0] + dx_vb / len_vb * 7.0 * mm + 1.5 * mm, b_ref[1] + dy_vb / len_vb * 7.0 * mm, f"R = {_fmt(R_m, 2)} m", th_txt, "TEXTE", halign=0, valign=2)

            delta_rad = engine.gon_to_rad(delta_g)
            out_len = 18.0 * mm
            dxf.add_line(vx, 0.0, vx + out_len * math.cos(delta_rad), out_len * math.sin(delta_rad), "AXE_RAZE")
            U_half_g = (200.0 - delta_g) / 2.0
            bis_ang = math.pi - engine.gon_to_rad(U_half_g)
            dxf.add_angle_arc(vx, 0.0, 10.5 * mm, bis_ang, math.pi, f"U/2 = {_fmt(U_half_g, 2)}g", th_txt * 0.9, arr_len * 0.75, arr_hw * 0.75, label_offset=2.2 * mm)
            dxf.add_angle_arc(vx, 0.0, 8.5 * mm, 0.0, delta_rad, f"αc = {_fmt(delta_g, 2)}g", th_txt * 0.9, arr_len * 0.75, arr_hw * 0.75, label_offset=2.2 * mm)

            if is_clc and delta_arc_g is not None and delta_arc_g < 180.0:
                t_local = R_m * math.tan(engine.gon_to_rad(delta_arc_g / 2.0))
                vp_x = x0_m + t_local * math.cos(a0_rad)
                vp_y = y0_m + t_local * math.sin(a0_rad)
                ext_t = 8.0 * mm
                dxf.add_line(x0_m, y0_m, vp_x + ext_t * math.cos(a0_rad), vp_y + ext_t * math.sin(a0_rad), "AXE_RAZE")
                dxf.add_arrow(vp_x + ext_t * math.cos(a0_rad), vp_y + ext_t * math.sin(a0_rad), a0_rad, arr_len, arr_hw, "AXE_RAZE")
                dxf.add_circle(vp_x, vp_y, 0.9 * mm, "PICHETI")
                dxf.add_text(vp_x + 1.8 * mm, vp_y - 2.2 * mm, "V'", th_txt, "PICHETI", halign=0, valign=2)

    elif is_arc_only and end_arc_pt is not None:
        bx, by = end_arc_pt
        dxf.add_line(0.0, 0.0, bx, by, "COTE")
        if end_arc_r is not None and end_arc_phi_g is not None:
            ang_c = math.degrees(math.atan2(by, bx))
            dxf.add_text(0.5 * bx, 0.5 * by + 1.8 * mm, f"r = {_fmt(end_arc_r, 2)} m", th_txt, "TEXTE", rot_deg=ang_c, halign=1, valign=1)
            dxf.add_angle_arc(0.0, 0.0, 0.52 * end_arc_r, 0.0, engine.gon_to_rad(end_arc_phi_g), f"φ = {_fmt(end_arc_phi_g, 4)}g", th_txt * 0.92, arr_len * 0.8, arr_hw * 0.8, label_offset=2.4 * mm)

        if show_vertex_V and T_total_m is not None and delta_g is not None:
            vx = T_total_m
            dxf.add_circle(vx, 0.0, 1.2 * mm, "PICHETI")
            dxf.add_text(vx + 1.8 * mm, -2.4 * mm, "V", th_txt * 1.1, "PICHETI", halign=0, valign=2)
            dx_vb, dy_vb = bx - vx, by
            len_vb = math.hypot(dx_vb, dy_vb)
            if len_vb > 1e-4:
                ext = 14.0 * mm
                dxf.add_line(vx, 0.0, bx + dx_vb / len_vb * ext, by + dy_vb / len_vb * ext, "AXE_RAZE")
                dxf.add_text(bx + dx_vb / len_vb * 8.0 * mm + 1.8 * mm, by + dy_vb / len_vb * 8.0 * mm, f"R = {_fmt(R_m, 2)} m", th_txt, "TEXTE", halign=0, valign=2)
            delta_rad = engine.gon_to_rad(delta_g)
            dxf.add_line(vx, 0.0, vx + 18.0 * mm * math.cos(delta_rad), 18.0 * mm * math.sin(delta_rad), "AXE_RAZE")
            U_half_g = (200.0 - delta_g) / 2.0
            bis_ang = math.pi - engine.gon_to_rad(U_half_g)
            dxf.add_angle_arc(vx, 0.0, 11.0 * mm, bis_ang, math.pi, f"U/2 = {_fmt(U_half_g, 2)}g", th_txt * 0.92, arr_len * 0.8, arr_hw * 0.8, label_offset=2.2 * mm)
            dxf.add_angle_arc(vx, 0.0, 8.5 * mm, 0.0, delta_rad, f"αc = {_fmt(delta_g, 4)}g", th_txt * 0.92, arr_len * 0.8, arr_hw * 0.8, label_offset=2.2 * mm)

    # Curbe reale 1:1 in metri
    if clothoid_curve:
        dxf.add_polyline(clothoid_curve, "CLOTOIDA")
    if arc_spec is not None:
        dxf.add_arc(arc_spec[0], arc_spec[1], arc_spec[2], arc_spec[3], arc_spec[4], "ARC_CERC")

    # Picheti pe curba
    for pk in pickets:
        px, py = pk["x"], pk["y"]
        r_c = pk_r * (1.2 if pk["key"] else 0.9)
        dxf.add_circle(px, py, r_c, "PICHETI")
        if pk["label"] != origin_tag:
            if pk["label"] == capat_label:
                dx_off, dy_off = 2.4 * mm, -2.2 * mm
            elif pk["label"] == "B" and show_full_center:
                dx_off, dy_off = 2.6 * mm, 1.4 * mm
            else:
                dx_off, dy_off = -1.6 * mm, 2.2 * mm
            dxf.add_text(px + dx_off, py + dy_off, pk["label"], th_pk, "PICHETI" if pk["key"] else "TEXTE", halign=1, valign=2)

    # Stiva de cote cumulate sub axa X + ordonate y (pe dreapta cand sunt aglomerate)
    y_label_band = 12.5 * mm
    dim_top_y = -y_label_band
    if dim_entries:
        last_dim_y = dim_top_y - (len(dim_entries) - 1) * row_h
        dxf.add_line(0.0, 0.0, 0.0, last_dim_y - 1.5 * mm, "COTE")

    prev_y_x = -1e9
    crowded_mode = False
    right_y_dims: list[tuple[float, float, str]] = []
    min_y_gap = 3.2 * mm

    for idx, (x_val, dim_lbl, y_val, y_lbl, _is_key) in enumerate(dim_entries):
        y_row = dim_top_y - idx * row_h
        top_y = y_val if y_val is not None else 0.0
        dxf.add_line(x_val, top_y, x_val, y_row - 1.0 * mm, "COTE")

        if y_lbl is not None and y_val is not None:
            if (not crowded_mode) and (x_val - prev_y_x >= min_y_gap):
                dxf.add_text(x_val - 1.1 * mm, -6.2 * mm, y_lbl, th_dim * 0.92, "TEXTE", rot_deg=90.0, halign=1, valign=2)
                prev_y_x = x_val
            else:
                crowded_mode = True
                right_y_dims.append((x_val, y_val, y_lbl))

        # Linie orizontala de cota cu sageti la ambele capete
        dxf.add_line(0.0, y_row, x_val, y_row, "COTE")
        if x_val > 2.4 * arr_len:
            dxf.add_arrow(0.0, y_row, math.pi, arr_len, arr_hw, "COTE")
            dxf.add_arrow(x_val, y_row, 0.0, arr_len, arr_hw, "COTE")
        dxf.add_text(0.5 * x_val, y_row + 1.0 * mm, dim_lbl, th_dim, "TEXTE", halign=1, valign=1)

    # Cote verticale y in dreapta curbei pentru pichetii aglomerati (ca 24.74 si 27.1 pe Curba 2)
    right_most_x = detail_xmax
    if right_y_dims:
        base_rx = max(detail_xmax, max(p[0] for p in right_y_dims)) + 4.0 * mm
        step_rx = 4.6 * mm
        for k_idx, (px_m, py_m, y_lbl) in enumerate(right_y_dims):
            rx = base_rx + k_idx * step_rx
            dxf.add_line(px_m, py_m, rx + 1.2 * mm, py_m, "COTE")
            dxf.add_line(rx, 0.0, rx, py_m, "COTE")
            dxf.add_arrow(rx, 0.0, -math.pi / 2.0, arr_len * 0.9, arr_hw * 0.9, "COTE")
            dxf.add_arrow(rx, py_m, math.pi / 2.0, arr_len * 0.9, arr_hw * 0.9, "COTE")
            dxf.add_text(rx - 1.1 * mm, 0.52 * py_m, y_lbl, th_dim * 0.92, "TEXTE", rot_deg=90.0, halign=1, valign=2)
            right_most_x = max(right_most_x, rx + 3.0 * mm)
        # Extindem axa X pana dincolo de ultima cota verticala
        if right_most_x + 4.0 * mm > x_right:
            dxf.add_line(x_right, 0.0, right_most_x + 4.0 * mm, 0.0, "AXE_RAZE")

    # -----------------------------------------------------------------------
    # TABELELE DE TRASARE DESENATE IN DREAPTA DETALIULUI GRAFIC
    # -----------------------------------------------------------------------
    table_x0 = max(x_right, right_most_x) + 18.0 * mm
    table_y_top = max(detail_ymax + 4.0 * mm, 24.0 * mm)

    if is_clc:
        m_cl = meta_by_table.get("clotoida_intrare", {})
        _, y_after_cl = _draw_clothoid_table_dxf(
            dxf, table_x0, table_y_top, tables["clotoida_intrare"], mm,
            title=m_cl.get("heading", "Curba - Clotoida"),
            capat_label=m_cl.get("capat_label", capat_label),
            origine_label=m_cl.get("origine_label", origine_label),
        )
        m_arc = meta_by_table.get("arc_central_Oi_0_0", {})
        _draw_clc_arc_table_dxf(
            dxf, table_x0, y_after_cl - 6.0 * mm, tables["arc_central_Oi_0_0"], mm,
            title=m_arc.get("heading", "Curba - Arc de cerc intermediar"),
            capat_label=m_arc.get("capat_label", capat_label),
            origine_label=m_arc.get("origine_label", origine_label),
            side_items=m_arc.get("side_items"),
        )
    elif is_arc_only:
        m_arc = meta_by_table.get("arc_cerc", {})
        _draw_simple_arc_table_dxf(
            dxf, table_x0, table_y_top, tables["arc_cerc"], mm,
            C_total_m=m_arc.get("C_total_m"),
            title=m_arc.get("heading", "Curba - Arc de cerc"),
            side_items=m_arc.get("side_items"),
        )
    elif is_clothoid_only:
        m_cl = meta_by_table.get("clotoida", {})
        _, y_after_cl = _draw_clothoid_table_dxf(
            dxf, table_x0, table_y_top, tables["clotoida"], mm,
            title=m_cl.get("heading", "Curba - Clotoida"),
            capat_label=m_cl.get("capat_label", capat_label),
            origine_label=m_cl.get("origine_label", origine_label),
        )
        if m_cl.get("side_items"):
            _draw_side_box_dxf(dxf, table_x0, y_after_cl - 6.0 * mm, m_cl["side_items"], mm)

    return dxf.to_bytes()
