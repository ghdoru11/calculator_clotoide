"""Generator SVG vectorial pentru detaliul de trasare al curbelor rutiere (conform plansei tehnice)."""
from __future__ import annotations

from html import escape
import math
from typing import Any

import clotoida_engine as engine
from table_views import clothoid_table_rows


def _fmt(val: float, digits: int = 2) -> str:
    return f"{val:.{digits}f}"


def _sample_clothoid(
    R_m: float, L_m: float, steps: int = 80, *, s_end_m: float | None = None,
) -> list[tuple[float, float]]:
    # L_m remains the nominal length defining A; s_end_m is the actual
    # station of Hi when the table endpoint is aligned to Annex I.
    A = engine.modul_clotoida(R_m, L_m)
    end = L_m if s_end_m is None else s_end_m
    pts: list[tuple[float, float]] = []
    for i in range(steps + 1):
        s = end * i / steps
        p = engine.punct_clotoida(s, A)
        pts.append((p.x_m, p.y_m))
    return pts


def _sample_arc_simple(R_m: float, beta_max_g: float, steps: int = 80) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for i in range(steps + 1):
        beta = engine.gon_to_rad(beta_max_g * i / steps)
        pts.append((R_m * math.sin(beta), R_m * (1.0 - math.cos(beta))))
    return pts


def _sample_arc_clc(
    R_m: float,
    x0: float,
    y0: float,
    alfa0_g: float,
    beta_max_g: float,
    steps: int = 80,
) -> list[tuple[float, float]]:
    a0 = engine.gon_to_rad(alfa0_g)
    ca, sa = math.cos(a0), math.sin(a0)
    pts: list[tuple[float, float]] = []
    for i in range(steps + 1):
        beta = engine.gon_to_rad(beta_max_g * i / steps)
        xl = R_m * math.sin(beta)
        yl = R_m * (1.0 - math.cos(beta))
        xg = x0 + xl * ca - yl * sa
        yg = y0 + xl * sa + yl * ca
        pts.append((xg, yg))
    return pts


def _svg_angle_arc(
    cx: float,
    cy: float,
    radius_px: float,
    ang1_math: float,
    ang2_math: float,
    label: str,
    *,
    label_offset_px: float = 14.0,
    font_size: float = 11.0,
) -> list[str]:
    da = ang2_math - ang1_math
    if abs(da) < 1e-4:
        return []
    x1 = cx + radius_px * math.cos(ang1_math)
    y1 = cy - radius_px * math.sin(ang1_math)
    x2 = cx + radius_px * math.cos(ang2_math)
    y2 = cy - radius_px * math.sin(ang2_math)
    large_arc = 1 if abs(da) > math.pi else 0
    sweep = 0 if da > 0 else 1
    mid = 0.5 * (ang1_math + ang2_math)
    lx = cx + (radius_px + label_offset_px) * math.cos(mid)
    ly = cy - (radius_px + label_offset_px) * math.sin(mid)
    anchor = "middle"
    if math.cos(mid) > 0.45:
        anchor = "start"
    elif math.cos(mid) < -0.45:
        anchor = "end"
    return [
        f'<path d="M {x1:.2f} {y1:.2f} A {radius_px:.2f} {radius_px:.2f} 0 {large_arc} {sweep} {x2:.2f} {y2:.2f}" '
        f'fill="none" stroke="#111827" stroke-width="0.9" marker-start="url(#arr-s)" marker-end="url(#arr-e)"/>',
        f'<text x="{lx:.2f}" y="{ly + 4:.2f}" font-size="{font_size:.1f}" fill="#111827" '
        f'text-anchor="{anchor}">{escape(label)}</text>',
    ]


def render_trasare_svg(
    mode: str,
    summary: dict[str, Any],
    tables: dict[str, list[dict]],
    *,
    title: str | None = None,
    capat_label: str = "Hi",
    origine_label: str = "Oi",
    svg_width: int = 1120,
) -> str:
    """Genereaza detaliul grafic de trasare in format SVG (scara izometrica 1:1 pe X/Y)."""
    clothoid_curve: list[tuple[float, float]] = []
    arc_curve: list[tuple[float, float]] = []
    pickets: list[dict[str, Any]] = []
    dim_entries: list[tuple[float, str, float | None, str | None, bool]] = []

    is_arc_only = "arc_cerc" in tables
    is_clc = "clotoida_intrare" in tables and "arc_central_Oi_0_0" in tables
    is_clothoid_only = "clotoida" in tables

    origin_tag = "Ti" if is_arc_only else origine_label
    subtitle = "Detaliu de trasare - reprezentare izometrică (X / Y la aceeași scară)"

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

    if is_arc_only:
        R_m = float(summary["R_m"])
        delta_g = float(summary["delta_g"])
        rows = tables["arc_cerc"]
        beta_max_g = max(float(p["beta_g"]) for p in rows)
        arc_curve = _sample_arc_simple(R_m, beta_max_g, steps=90)
        if delta_g < 185.0 and abs(beta_max_g - delta_g / 2.0) < 1e-6:
            T_total_m = float(summary["tangenta_T_m"])
        for p in rows:
            x = float(p["x_local_m"])
            y = abs(float(p["y_local_m"]))
            lbl = str(p["pichet"])
            pickets.append({"x": x, "y": y, "label": lbl, "kind": "arc", "key": lbl in {"Ti", "B", "Te"}})
            if x > 1e-6:
                dim_entries.append((x, _fmt(x, 2), y, _fmt(y, 2), lbl in {"B", "Te"}))
        last_p = rows[-1]
        end_arc_pt = (float(last_p["x_local_m"]), abs(float(last_p["y_local_m"])))
        end_arc_r = float(last_p["r_m"])
        end_arc_phi_g = float(last_p["phi_g"])
        if T_total_m is not None:
            dim_entries.append((T_total_m, f"TiV = {_fmt(T_total_m, 2)}", None, None, True))
        if title is None:
            title = f"Detaliu de trasare - Arc de cerc (R = {_fmt(R_m, 2)} m, αc = {_fmt(delta_g, 4)}g)"

    elif is_clc:
        geom = summary["geometrie_CLC"]
        real = summary["clotoida_reala"]
        R_m = float(real["R_m"])
        L_m = float(real["L_m"])
        delta_g = float(geom["delta_total_g"])
        delta_arc_g = float(geom["delta_arc_central_g"])
        alfa0_g = float(real["alfa0_g"])
        x0_m = float(real["x0_m"])
        y0_m = float(real["y0_m"])
        r0_m = float(real["r0_m"])
        phi0_g = float(real["phi0_g"])
        gamma0_g = float(real["gamma0_g"])
        k_m = float(real["k_m"])
        p_m = float(real["p_m"])
        b_m = real.get("b_m")
        n_m = real.get("n_m")
        if geom.get("T_total_m") is not None and delta_g < 185.0:
            T_total_m = float(geom["T_total_m"])

        hi_row = max(tables["clotoida_intrare"], key=lambda p: float(p["s_m"]))
        s_hi_actual = float(hi_row["s_m"])
        alfa0_g = float(hi_row["alfa_g"])
        x0_m = float(hi_row["x_m"])
        y0_m = float(hi_row["y_m"])
        r0_m = float(hi_row["r_m"])
        phi0_g = float(hi_row["phi_g"])
        gamma0_g = float(hi_row["gamma_g"])
        a0_r_tmp = engine.gon_to_rad(alfa0_g)
        k_m = x0_m - R_m * math.sin(a0_r_tmp)
        p_m = y0_m - R_m * (1.0 - math.cos(a0_r_tmp))
        b_m = (y0_m / math.cos(a0_r_tmp)) if math.cos(a0_r_tmp) > 0.1 else None
        n_m = (x0_m + y0_m * math.tan(a0_r_tmp)) if math.cos(a0_r_tmp) > 0.1 else None
        A_actual = engine.modul_clotoida(R_m, L_m)
        clothoid_curve = [
            (engine.punct_clotoida(s_hi_actual * i / 80, A_actual).x_m,
             engine.punct_clotoida(s_hi_actual * i / 80, A_actual).y_m)
            for i in range(81)
        ]
        arc_rows = tables["arc_central_Oi_0_0"]
        beta_max_g = max(float(p["beta_g"]) for p in arc_rows)
        arc_curve = _sample_arc_clc(R_m, x0_m, y0_m, alfa0_g, beta_max_g, steps=90)

        _, cl_rows_desc = clothoid_table_rows(
            tables["clotoida_intrare"], capat_label=capat_label, origine_label=origine_label
        )
        cl_dims: list[tuple[float, str, float | None, str | None, bool]] = []
        for rec in reversed(cl_rows_desc):
            lbl = str(rec[0])
            x = float(rec[6])
            y = float(rec[8])
            pickets.append({"x": x, "y": y, "label": lbl, "kind": "clothoid", "key": lbl in {origine_label, capat_label}})
            if x > 1e-6:
                is_hi = lbl == capat_label
                dim_lbl = f"x₀ = {_fmt(x, 2)}" if is_hi else _fmt(x, 2)
                y_lbl = f"y₀ = {_fmt(y, 2)}" if is_hi else _fmt(y, 2)
                cl_dims.append((x, dim_lbl, y, y_lbl, is_hi))

        if k_m > 1e-6:
            cl_dims.append((k_m, f"x'₀ = {_fmt(k_m, 2)}", None, None, True))
        cl_dims.sort(key=lambda d: (d[0], 0 if d[2] is not None else 1))
        dim_entries.extend(cl_dims)

        for p in arc_rows[1:]:
            lbl = str(p["pichet"])
            x = float(p["x_global_m"])
            y = abs(float(p["y_global_m"]))
            pickets.append({"x": x, "y": y, "label": lbl, "kind": "arc", "key": lbl in {"B", "He", "Se"}})
            dim_entries.append((x, _fmt(x, 2), y, _fmt(y, 2), lbl in {"B", "He", "Se"}))

        last_arc = arc_rows[-1]
        end_arc_pt = (float(last_arc["x_global_m"]), abs(float(last_arc["y_global_m"])))
        if T_total_m is not None and abs(beta_max_g - delta_arc_g / 2.0) < 1e-6:
            dim_entries.append((T_total_m, f"{origine_label}V = {_fmt(T_total_m, 2)}", None, None, True))
        if title is None:
            title = (
                f"Detaliu de trasare - CLC "
                f"(R = {_fmt(R_m, 2)} m, L = {_fmt(L_m, 2)} m, αc = {_fmt(delta_g, 4)}g)"
            )

    elif is_clothoid_only:
        real = summary["clotoida_reala"]
        R_m = float(real["R_m"])
        L_m = float(real["L_m"])
        alfa0_g = float(real["alfa0_g"])
        x0_m = float(real["x0_m"])
        y0_m = float(real["y0_m"])
        r0_m = float(real["r0_m"])
        phi0_g = float(real["phi0_g"])
        gamma0_g = float(real["gamma0_g"])
        k_m = float(real["k_m"])
        p_m = float(real["p_m"])
        b_m = real.get("b_m")
        n_m = real.get("n_m")

        geom_cc = summary.get("geometrie_CC")
        if geom_cc is not None:
            delta_g = float(geom_cc["delta_total_g"])
            if delta_g < 185.0 and geom_cc.get("T_total_m") is not None:
                T_total_m = float(geom_cc["T_total_m"])

        hi_row = max(tables["clotoida"], key=lambda p: float(p["s_m"]))
        s_hi_actual = float(hi_row["s_m"])
        # Preserve the nominal plot for an unaligned endpoint. For aligned
        # Hi, use the same actual endpoint geometry as the DXF export.
        if not math.isclose(s_hi_actual, L_m, rel_tol=1e-12, abs_tol=1e-10):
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
            clothoid_curve = _sample_clothoid(R_m, L_m, steps=90, s_end_m=s_hi_actual)
        else:
            clothoid_curve = _sample_clothoid(R_m, L_m, steps=90)
        _, cl_rows_desc = clothoid_table_rows(
            tables["clotoida"], capat_label=capat_label, origine_label=origine_label
        )
        for rec in reversed(cl_rows_desc):
            lbl = str(rec[0])
            x = float(rec[6])
            y = float(rec[8])
            pickets.append({"x": x, "y": y, "label": lbl, "kind": "clothoid", "key": lbl in {origine_label, capat_label}})
            if x > 1e-6:
                is_hi = lbl == capat_label
                dim_lbl = f"x₀ = {_fmt(x, 2)}" if is_hi else _fmt(x, 2)
                y_lbl = f"y₀ = {_fmt(y, 2)}" if is_hi else _fmt(y, 2)
                dim_entries.append((x, dim_lbl, y, y_lbl, is_hi))
        if k_m > 1e-6:
            dim_entries.append((k_m, f"x'₀ = {_fmt(k_m, 2)}", None, None, True))
        if T_total_m is not None:
            dim_entries.append((T_total_m, f"{origine_label}V = {_fmt(T_total_m, 2)}", None, None, True))
        if title is None:
            if geom_cc is not None:
                title = (
                    f"Detaliu de trasare - Clotoidă-Clotoidă (CC) "
                    f"(R = {_fmt(R_m, 2)} m, L = {_fmt(L_m, 2)} m, U = {_fmt(geom_cc['U_g'], 4)}g)"
                )
            else:
                title = f"Detaliu de trasare - Clotoidă (R = {_fmt(R_m, 2)} m, L = {_fmt(L_m, 2)} m)"

    all_curve_pts = clothoid_curve + arc_curve
    wx_curve_max = max((p[0] for p in all_curve_pts), default=10.0)
    wy_curve_max = max((p[1] for p in all_curve_pts), default=5.0)
    wx_curve_min = min((p[0] for p in all_curve_pts), default=0.0)

    show_vertex_V = (
        T_total_m is not None
        and delta_g is not None
        and delta_g < 185.0
        and T_total_m <= max(2.2 * wx_curve_max, wx_curve_max + 25.0)
    )
    if not show_vertex_V:
        dim_entries = [d for d in dim_entries if not (d[2] is None and "V =" in d[1])]

    center_pt: tuple[float, float] | None = None
    if is_clc or is_clothoid_only:
        assert k_m is not None and p_m is not None
        center_pt = (k_m, R_m + p_m)
    elif is_arc_only:
        center_pt = (0.0, R_m)

    show_full_center = (
        center_pt is not None
        and (delta_g is not None and delta_g >= 185.0 or (center_pt[1] <= 1.35 * max(wy_curve_max, 1e-6)))
    )

    wx_min = min(0.0, wx_curve_min)
    wx_max = max(wx_curve_max, T_total_m if show_vertex_V and T_total_m else 0.0)
    if show_full_center and center_pt is not None:
        wx_min = min(wx_min, center_pt[0])
        wx_max = max(wx_max, center_pt[0])
    wy_max = wy_curve_max
    if show_full_center and center_pt is not None:
        wy_max = max(wy_max, center_pt[1])

    if is_clothoid_only:
        dim_entries.sort(key=lambda d: (d[0], 0 if d[2] is not None else 1))

    margin_left = 78.0
    margin_right = 140.0 if show_vertex_V else 95.0
    title_band = 56.0
    top_pad = 42.0
    y_label_band = 52.0
    row_h = 20.0
    bottom_pad = 22.0

    draw_w = svg_width - margin_left - margin_right
    span_x = max(wx_max - wx_min, 1e-3)
    span_y = max(wy_max, span_x * 0.14)

    scale_x = draw_w / (span_x * 1.06)
    max_curve_h_px = 460.0
    min_curve_h_px = 160.0
    scale = min(scale_x, max_curve_h_px / (span_y * 1.18))
    curve_h_px = max(min_curve_h_px, span_y * scale * 1.18)

    axis_y = title_band + top_pad + curve_h_px
    dim_stack_h = len(dim_entries) * row_h
    svg_height = int(math.ceil(axis_y + y_label_band + dim_stack_h + bottom_pad))

    def tx(wx: float) -> float:
        return margin_left + (wx - wx_min) * scale

    def ty(wy: float) -> float:
        return axis_y - wy * scale

    ox_px, oy_px = tx(0.0), ty(0.0)

    out: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {svg_width} {svg_height}" '
        f'width="100%" style="max-width:{svg_width}px;height:auto;background:#ffffff;'
        f'border:1px solid #cbd5e1;border-radius:4px;font-family:Arial,Helvetica,sans-serif;">',
        "<defs>",
        '<marker id="arr-e" viewBox="0 0 10 6" refX="9.5" refY="3" markerWidth="7" markerHeight="5" orient="auto">'
        '<path d="M 0 0 L 10 3 L 0 6 z" fill="#111827"/></marker>',
        '<marker id="arr-s" viewBox="0 0 10 6" refX="0.5" refY="3" markerWidth="7" markerHeight="5" orient="auto">'
        '<path d="M 10 0 L 0 3 L 10 6 z" fill="#111827"/></marker>',
        '<marker id="arr-ax" viewBox="0 0 10 8" refX="9.5" refY="4" markerWidth="9" markerHeight="7" orient="auto">'
        '<path d="M 0 0 L 10 4 L 0 8 z" fill="#111827"/></marker>',
        "</defs>",
        f'<rect x="0" y="0" width="{svg_width}" height="{svg_height}" fill="#ffffff"/>',
        f'<text x="{svg_width / 2:.1f}" y="28" text-anchor="middle" font-size="18" font-weight="700" fill="#111827">{escape(title)}</text>',
        f'<text x="{svg_width / 2:.1f}" y="46" text-anchor="middle" font-size="12" fill="#475569">{escape(subtitle)}</text>',
    ]

    x_axis_left = max(18.0, ox_px - 52.0)
    x_axis_right = min(svg_width - 22.0, tx(wx_max) + (85.0 if show_vertex_V else 50.0))
    y_axis_top = title_band + 16.0

    out.append(f'<line x1="{x_axis_left:.2f}" y1="{oy_px:.2f}" x2="{ox_px:.2f}" y2="{oy_px:.2f}" stroke="#dc2626" stroke-width="1.4"/>')
    out.append(f'<text x="{ox_px - 6:.2f}" y="{oy_px - 5:.2f}" text-anchor="end" font-size="11" fill="#111827">Aliniament</text>')
    out.append(
        f'<line x1="{ox_px:.2f}" y1="{oy_px:.2f}" x2="{x_axis_right:.2f}" y2="{oy_px:.2f}" '
        f'stroke="#111827" stroke-width="1.2" marker-end="url(#arr-ax)"/>'
    )
    out.append(f'<text x="{x_axis_right + 4:.2f}" y="{oy_px + 4:.2f}" font-size="12" font-weight="700" fill="#111827">x</text>')
    out.append(
        f'<line x1="{ox_px:.2f}" y1="{oy_px:.2f}" x2="{ox_px:.2f}" y2="{y_axis_top:.2f}" '
        f'stroke="#111827" stroke-width="1.2" marker-end="url(#arr-ax)"/>'
    )
    out.append(f'<text x="{ox_px - 10:.2f}" y="{y_axis_top + 6:.2f}" text-anchor="end" font-size="12" font-weight="700" fill="#111827">y</text>')
    out.append(f'<text x="{ox_px - 5:.2f}" y="{oy_px + 15:.2f}" text-anchor="end" font-size="12" font-weight="700" fill="#1d4ed8">{escape(origin_tag)}</text>')

    if (is_clc or is_clothoid_only) and k_m is not None and p_m is not None and x0_m is not None and y0_m is not None and alfa0_g is not None:
        kx_px = tx(k_m)
        x0_px, y0_px = tx(x0_m), ty(y0_m)
        a0_rad = engine.gon_to_rad(alfa0_g)

        out.append(f'<text x="{kx_px - 4:.2f}" y="{oy_px + 15:.2f}" text-anchor="end" font-size="11" font-weight="700" fill="#1d4ed8">Ti</text>')

        if show_full_center and center_pt is not None:
            ocx_px, ocy_px = tx(center_pt[0]), ty(center_pt[1])
            out.append(f'<line x1="{kx_px:.2f}" y1="{oy_px:.2f}" x2="{ocx_px:.2f}" y2="{ocy_px:.2f}" stroke="#334155" stroke-width="1.0"/>')
            mid_ry = 0.5 * (oy_px + ocy_px)
            out.append(
                f'<text x="{kx_px + 12:.2f}" y="{mid_ry:.2f}" text-anchor="middle" font-size="11" fill="#111827" '
                f'transform="rotate(90 {kx_px + 12:.2f} {mid_ry:.2f})">R + Δ = {_fmt(R_m + p_m, 2)} m</text>'
            )
            out.append(f'<line x1="{ocx_px:.2f}" y1="{ocy_px:.2f}" x2="{x0_px:.2f}" y2="{y0_px:.2f}" stroke="#334155" stroke-width="1.0"/>')
            mx_r, my_r = 0.5 * (ocx_px + x0_px), 0.5 * (ocy_px + y0_px)
            ang_r_deg = math.degrees(math.atan2(y0_px - ocy_px, x0_px - ocx_px))
            if ang_r_deg > 90 or ang_r_deg < -90:
                ang_r_deg += 180
            out.append(
                f'<text x="{mx_r:.2f}" y="{my_r - 5:.2f}" text-anchor="middle" font-size="11" fill="#111827" '
                f'transform="rotate({ang_r_deg:.1f} {mx_r:.2f} {my_r - 5:.2f})">R = {_fmt(R_m, 2)} m</text>'
            )
            if end_arc_pt is not None:
                bx_px, by_px = tx(end_arc_pt[0]), ty(end_arc_pt[1])
                out.append(f'<line x1="{ocx_px:.2f}" y1="{ocy_px:.2f}" x2="{bx_px:.2f}" y2="{by_px:.2f}" stroke="#334155" stroke-width="1.0"/>')
                mx_b, my_b = 0.5 * (ocx_px + bx_px), 0.5 * (ocy_px + by_px)
                ang_b_deg = math.degrees(math.atan2(by_px - ocy_px, bx_px - ocx_px))
                if ang_b_deg > 90 or ang_b_deg < -90:
                    ang_b_deg += 180
                out.append(
                    f'<text x="{mx_b:.2f}" y="{my_b - 6:.2f}" text-anchor="middle" font-size="11" fill="#111827" '
                    f'transform="rotate({ang_b_deg:.1f} {mx_b:.2f} {my_b - 6:.2f})">R = {_fmt(R_m, 2)} m</text>'
                )
        else:
            top_rd = max(y_axis_top + 14.0, oy_px - max(95.0, curve_h_px * 0.55))
            out.append(f'<line x1="{kx_px:.2f}" y1="{oy_px:.2f}" x2="{kx_px:.2f}" y2="{top_rd:.2f}" stroke="#475569" stroke-width="0.95" stroke-dasharray="6,3"/>')
            out.append(
                f'<text x="{kx_px + 11:.2f}" y="{(oy_px + top_rd) / 2:.2f}" text-anchor="middle" font-size="11" fill="#111827" '
                f'transform="rotate(90 {kx_px + 11:.2f} {(oy_px + top_rd) / 2:.2f})">R + Δ = {_fmt(R_m + p_m, 2)} m</text>'
            )
            nx, ny = -math.sin(a0_rad), math.cos(a0_rad)
            ray_len = min(130.0, max(75.0, curve_h_px * 0.55))
            rx_end, ry_end = x0_px + nx * ray_len, y0_px - ny * ray_len
            out.append(f'<line x1="{x0_px:.2f}" y1="{y0_px:.2f}" x2="{rx_end:.2f}" y2="{ry_end:.2f}" stroke="#334155" stroke-width="1.0" marker-end="url(#arr-ax)"/>')
            mx_r, my_r = 0.5 * (x0_px + rx_end), 0.5 * (y0_px + ry_end)
            ang_r_deg = math.degrees(math.atan2(ry_end - y0_px, rx_end - x0_px))
            if ang_r_deg > 90 or ang_r_deg < -90:
                ang_r_deg += 180
            out.append(
                f'<text x="{mx_r + 10:.2f}" y="{my_r:.2f}" text-anchor="middle" font-size="11" fill="#111827" '
                f'transform="rotate({ang_r_deg:.1f} {mx_r + 10:.2f} {my_r:.2f})">R = {_fmt(R_m, 2)} m</text>'
            )

        if b_m is not None and n_m is not None and n_m <= wx_max * 1.15:
            nx_px = tx(n_m)
            out.append(f'<line x1="{x0_px:.2f}" y1="{y0_px:.2f}" x2="{nx_px:.2f}" y2="{oy_px:.2f}" stroke="#64748b" stroke-width="0.9"/>')
            mx_b2, my_b2 = 0.5 * (x0_px + nx_px), 0.5 * (y0_px + oy_px)
            ang_b2 = math.degrees(math.atan2(oy_px - y0_px, nx_px - x0_px))
            out.append(
                f'<text x="{mx_b2 + 9:.2f}" y="{my_b2:.2f}" text-anchor="middle" font-size="10" fill="#111827" '
                f'transform="rotate({ang_b2:.1f} {mx_b2 + 9:.2f} {my_b2:.2f})">b = {_fmt(b_m, 2)} m</text>'
            )
        if gamma0_g is not None and phi0_g is not None:
            # Unghi gamma intre coarda Hi->Oi (pi + phi0) si normala interioara (pi/2 + a0)
            ang_norm = math.pi / 2.0 + a0_rad
            ang_chord_back = math.pi + engine.gon_to_rad(phi0_g)
            out.extend(_svg_angle_arc(x0_px, y0_px, 30.0, ang_norm, ang_chord_back, f"γ = {_fmt(gamma0_g, 2)}g", label_offset_px=10.0, font_size=9.5))

        out.append(f'<line x1="{ox_px:.2f}" y1="{oy_px:.2f}" x2="{x0_px:.2f}" y2="{y0_px:.2f}" stroke="#111827" stroke-width="0.95"/>')
        if r0_m is not None and phi0_g is not None:
            mx_c, my_c = 0.48 * ox_px + 0.52 * x0_px, 0.48 * oy_px + 0.52 * y0_px
            ang_c_deg = math.degrees(math.atan2(y0_px - oy_px, x0_px - ox_px))
            out.append(
                f'<text x="{mx_c:.2f}" y="{my_c - 6:.2f}" text-anchor="middle" font-size="11" fill="#111827" '
                f'transform="rotate({ang_c_deg:.1f} {mx_c:.2f} {my_c - 6:.2f})">r₀ = {_fmt(r0_m, 2)} m</text>'
            )
            phi_rad = engine.gon_to_rad(phi0_g)
            chord_px = math.hypot(x0_px - ox_px, y0_px - oy_px)
            if chord_px > 60:
                out.extend(_svg_angle_arc(ox_px, oy_px, min(chord_px * 0.42, 130.0), 0.0, phi_rad, f"φ₀ = {_fmt(phi0_g, 4)}g", label_offset_px=6.0, font_size=10.0))

        if math.tan(a0_rad) > 1e-5:
            x_tan_int = x0_m - y0_m / math.tan(a0_rad)
            xt_px = tx(x_tan_int)
            out.append(f'<line x1="{xt_px:.2f}" y1="{oy_px:.2f}" x2="{x0_px:.2f}" y2="{y0_px:.2f}" stroke="#111827" stroke-width="0.9"/>')
            tan_seg_px = math.hypot(x0_px - xt_px, y0_px - oy_px)
            if tan_seg_px > 35:
                out.extend(_svg_angle_arc(xt_px, oy_px, min(tan_seg_px * 0.45, 58.0), 0.0, a0_rad, f"α₀ = {_fmt(alfa0_g, 4)}g", label_offset_px=8.0, font_size=10.5))

        if show_vertex_V and T_total_m is not None and delta_g is not None:
            vx_px = tx(T_total_m)
            out.append(f'<circle cx="{vx_px:.2f}" cy="{oy_px:.2f}" r="4.5" fill="none" stroke="#111827" stroke-width="1.1"/>')
            out.append(f'<circle cx="{vx_px:.2f}" cy="{oy_px:.2f}" r="1.8" fill="#111827"/>')
            out.append(f'<text x="{vx_px + 7:.2f}" y="{oy_px + 15:.2f}" font-size="12" font-weight="700" fill="#1d4ed8">V</text>')

            b_ref = end_arc_pt if end_arc_pt is not None else (x0_m, y0_m)
            bx_px, by_px = tx(b_ref[0]), ty(b_ref[1])
            dx_vb, dy_vb = bx_px - vx_px, by_px - oy_px
            len_vb = math.hypot(dx_vb, dy_vb)
            if len_vb > 1.0:
                ext = 52.0
                out.append(
                    f'<line x1="{vx_px:.2f}" y1="{oy_px:.2f}" '
                    f'x2="{bx_px + dx_vb / len_vb * ext:.2f}" y2="{by_px + dy_vb / len_vb * ext:.2f}" '
                    f'stroke="#111827" stroke-width="1.0"/>'
                )
                if not show_full_center and end_arc_pt is not None:
                    rx_lbl = bx_px + dx_vb / len_vb * 28.0
                    ry_lbl = by_px + dy_vb / len_vb * 28.0
                    out.append(f'<text x="{rx_lbl + 6:.2f}" y="{ry_lbl:.2f}" font-size="10.5" fill="#111827">R = {_fmt(R_m, 2)} m</text>')

            delta_rad = engine.gon_to_rad(delta_g)
            out_len = 80.0
            out.append(
                f'<line x1="{vx_px:.2f}" y1="{oy_px:.2f}" '
                f'x2="{vx_px + out_len * math.cos(delta_rad):.2f}" y2="{oy_px - out_len * math.sin(delta_rad):.2f}" '
                f'stroke="#111827" stroke-width="1.0"/>'
            )
            U_half_g = (200.0 - delta_g) / 2.0
            bis_ang_math = math.pi - engine.gon_to_rad(U_half_g)
            out.extend(_svg_angle_arc(vx_px, oy_px, 42.0, bis_ang_math, math.pi, f"U/2 = {_fmt(U_half_g, 2)}g", label_offset_px=10.0, font_size=10.0))
            out.extend(_svg_angle_arc(vx_px, oy_px, 34.0, 0.0, delta_rad, f"αc = {_fmt(delta_g, 2)}g", label_offset_px=8.0, font_size=10.0))

            if is_clc and delta_arc_g is not None and delta_arc_g < 180.0:
                t_local = R_m * math.tan(engine.gon_to_rad(delta_arc_g / 2.0))
                vp_x = x0_m + t_local * math.cos(a0_rad)
                vp_y = y0_m + t_local * math.sin(a0_rad)
                vpx_px, vpy_px = tx(vp_x), ty(vp_y)
                out.append(
                    f'<line x1="{x0_px:.2f}" y1="{y0_px:.2f}" '
                    f'x2="{vpx_px + 34 * math.cos(a0_rad):.2f}" y2="{vpy_px - 34 * math.sin(a0_rad):.2f}" '
                    f'stroke="#111827" stroke-width="0.9" marker-end="url(#arr-ax)"/>'
                )
                out.append(f'<circle cx="{vpx_px:.2f}" cy="{vpy_px:.2f}" r="3.0" fill="#ffffff" stroke="#111827" stroke-width="1.0"/>')
                out.append(f'<text x="{vpx_px + 6:.2f}" y="{vpy_px + 13:.2f}" font-size="11" font-weight="700" fill="#1d4ed8">V\'</text>')

    elif is_arc_only and end_arc_pt is not None:
        bx_px, by_px = tx(end_arc_pt[0]), ty(end_arc_pt[1])
        out.append(f'<line x1="{ox_px:.2f}" y1="{oy_px:.2f}" x2="{bx_px:.2f}" y2="{by_px:.2f}" stroke="#111827" stroke-width="0.95"/>')
        if end_arc_r is not None and end_arc_phi_g is not None:
            mx_c, my_c = 0.5 * (ox_px + bx_px), 0.5 * (oy_px + by_px)
            ang_c_deg = math.degrees(math.atan2(by_px - oy_px, bx_px - ox_px))
            out.append(
                f'<text x="{mx_c:.2f}" y="{my_c - 6:.2f}" text-anchor="middle" font-size="11" fill="#111827" '
                f'transform="rotate({ang_c_deg:.1f} {mx_c:.2f} {my_c - 6:.2f})">r = {_fmt(end_arc_r, 2)} m</text>'
            )
            chord_px = math.hypot(bx_px - ox_px, by_px - oy_px)
            out.extend(_svg_angle_arc(ox_px, oy_px, min(chord_px * 0.55, 220.0), 0.0, engine.gon_to_rad(end_arc_phi_g), f"φ = {_fmt(end_arc_phi_g, 4)}g", label_offset_px=10.0, font_size=10.5))

        if show_vertex_V and T_total_m is not None and delta_g is not None:
            vx_px = tx(T_total_m)
            out.append(f'<circle cx="{vx_px:.2f}" cy="{oy_px:.2f}" r="4.0" fill="none" stroke="#111827" stroke-width="1.0"/>')
            out.append(f'<text x="{vx_px + 6:.2f}" y="{oy_px + 15:.2f}" font-size="12" font-weight="700" fill="#1d4ed8">V</text>')
            dx_vb, dy_vb = bx_px - vx_px, by_px - oy_px
            len_vb = math.hypot(dx_vb, dy_vb)
            if len_vb > 1.0:
                out.append(
                    f'<line x1="{vx_px:.2f}" y1="{oy_px:.2f}" '
                    f'x2="{bx_px + dx_vb / len_vb * 55:.2f}" y2="{by_px + dy_vb / len_vb * 55:.2f}" '
                    f'stroke="#111827" stroke-width="1.0"/>'
                )
                out.append(
                    f'<text x="{bx_px + dx_vb / len_vb * 35 + 8:.2f}" y="{by_px + dy_vb / len_vb * 35:.2f}" '
                    f'font-size="11" fill="#111827">R = {_fmt(R_m, 2)} m</text>'
                )
            delta_rad = engine.gon_to_rad(delta_g)
            out.append(
                f'<line x1="{vx_px:.2f}" y1="{oy_px:.2f}" '
                f'x2="{vx_px + 80 * math.cos(delta_rad):.2f}" y2="{oy_px - 80 * math.sin(delta_rad):.2f}" '
                f'stroke="#111827" stroke-width="1.0"/>'
            )
            U_half_g = (200.0 - delta_g) / 2.0
            bis_ang_math = math.pi - engine.gon_to_rad(U_half_g)
            out.extend(_svg_angle_arc(vx_px, oy_px, 46.0, bis_ang_math, math.pi, f"U/2 = {_fmt(U_half_g, 2)}g", label_offset_px=10.0, font_size=10.5))
            out.extend(_svg_angle_arc(vx_px, oy_px, 34.0, 0.0, delta_rad, f"αc = {_fmt(delta_g, 4)}g", label_offset_px=8.0, font_size=10.5))

    if clothoid_curve:
        pts_str = " ".join(f"{tx(x):.2f},{ty(y):.2f}" for x, y in clothoid_curve)
        out.append(f'<polyline points="{pts_str}" fill="none" stroke="#dc2626" stroke-width="2.1"/>')
    if arc_curve:
        pts_str = " ".join(f"{tx(x):.2f},{ty(y):.2f}" for x, y in arc_curve)
        out.append(f'<polyline points="{pts_str}" fill="none" stroke="#1d4ed8" stroke-width="2.1"/>')

    for pk in pickets:
        px, py = tx(pk["x"]), ty(pk["y"])
        is_key = pk["key"]
        stroke_c = "#1d4ed8" if is_key else "#111827"
        rad_c = 3.2 if is_key else 2.5
        out.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="{rad_c}" fill="#ffffff" stroke="{stroke_c}" stroke-width="1.3"/>')
        if pk["label"] != origin_tag:
            lbl_color = "#1d4ed8" if is_key else "#111827"
            fw = "700" if is_key else "400"
            dy_off = -9.0 if pk["label"] != capat_label else 14.0
            dx_off = 0.0 if pk["label"] != capat_label else 10.0
            if pk["label"] == "B" and show_full_center:
                dx_off, dy_off = 12.0, -4.0
            out.append(
                f'<text x="{px + dx_off:.2f}" y="{py + dy_off:.2f}" text-anchor="middle" '
                f'font-size="11" font-weight="{fw}" fill="{lbl_color}">{escape(pk["label"])}</text>'
            )

    dim_top_y = axis_y + y_label_band
    if dim_entries:
        last_dim_y = dim_top_y + (len(dim_entries) - 1) * row_h
        out.append(f'<line x1="{ox_px:.2f}" y1="{oy_px:.2f}" x2="{ox_px:.2f}" y2="{last_dim_y + 4:.2f}" stroke="#111827" stroke-width="0.9"/>')

    prev_y_label_x = -1e9
    crowded_y = False
    right_y_used: list[float] = []
    for idx, (x_val, dim_lbl, y_val, y_lbl, is_bold) in enumerate(dim_entries):
        xp = tx(x_val)
        y_row = dim_top_y + idx * row_h
        top_drop_y = ty(y_val) if y_val is not None else oy_px

        out.append(f'<line x1="{xp:.2f}" y1="{top_drop_y:.2f}" x2="{xp:.2f}" y2="{y_row + 3:.2f}" stroke="#475569" stroke-width="0.75"/>')

        if y_lbl is not None and y_val is not None:
            if (not crowded_y) and (xp - prev_y_label_x >= 12.5):
                ly_pos = axis_y + 26.0
                out.append(
                    f'<text x="{xp - 3.5:.2f}" y="{ly_pos:.2f}" text-anchor="middle" font-size="10" '
                    f'font-weight="{"700" if is_bold else "400"}" fill="#111827" '
                    f'transform="rotate(-90 {xp - 3.5:.2f} {ly_pos:.2f})">{escape(y_lbl)}</text>'
                )
                prev_y_label_x = xp
            else:
                crowded_y = True
                ry_pos = ty(y_val) + 4.0
                while any(abs(ry_pos - u) < 13.0 for u in right_y_used):
                    ry_pos -= 13.0
                right_y_used.append(ry_pos)
                out.append(
                    f'<line x1="{xp:.2f}" y1="{ty(y_val):.2f}" x2="{xp + 16:.2f}" y2="{ry_pos - 3:.2f}" stroke="#64748b" stroke-width="0.65"/>'
                )
                out.append(
                    f'<text x="{xp + 19:.2f}" y="{ry_pos:.2f}" text-anchor="start" font-size="10" '
                    f'font-weight="700" fill="#111827">y = {escape(y_lbl)}</text>'
                )

        out.append(
            f'<line x1="{ox_px:.2f}" y1="{y_row:.2f}" x2="{xp:.2f}" y2="{y_row:.2f}" '
            f'stroke="#111827" stroke-width="0.85" marker-start="url(#arr-s)" marker-end="url(#arr-e)"/>'
        )
        mid_x = 0.5 * (ox_px + xp)
        fw = "700" if is_bold else "400"
        out.append(
            f'<text x="{mid_x:.2f}" y="{y_row - 3.5:.2f}" text-anchor="middle" font-size="10.5" '
            f'font-weight="{fw}" fill="#111827">{escape(dim_lbl)}</text>'
        )

    leg_x = svg_width - 190
    leg_y = title_band + 8
    leg_items = []
    if clothoid_curve:
        leg_items.append(("#dc2626", "Clotoidă"))
    if arc_curve:
        leg_items.append(("#1d4ed8", "Arc de cerc"))
    if leg_items:
        leg_h = 14 + 18 * len(leg_items)
        out.append(f'<rect x="{leg_x}" y="{leg_y}" width="168" height="{leg_h}" rx="3" fill="#ffffff" fill-opacity="0.92" stroke="#cbd5e1" stroke-width="0.9"/>')
        for i, (col, lbl) in enumerate(leg_items):
            yy = leg_y + 16 + i * 18
            out.append(f'<line x1="{leg_x + 10}" y1="{yy - 4}" x2="{leg_x + 36}" y2="{yy - 4}" stroke="{col}" stroke-width="2.4"/>')
            out.append(f'<text x="{leg_x + 44}" y="{yy}" font-size="11" fill="#111827">{escape(lbl)}</text>')

    out.append("</svg>")
    return "\n".join(out)
