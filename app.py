"""Interfață Streamlit pentru motorul analitic de clotoide v2.0.
Aliniată la Seminar S6 (Diaconu, Dicu & Răcănel) și planșele de trasare 1:200.
"""
from __future__ import annotations

import csv
import io
import json
import math
import zipfile
from dataclasses import asdict
from typing import Any

import streamlit as st

import clotoida_engine as engine
from excel_export import build_excel_bytes
from plot_trasare import render_trasare_svg
from table_views import render_html


def dataframe(rows: list[dict]) -> None:
    st.dataframe(rows, use_container_width=True, hide_index=True)


def as_rows(values: dict) -> list[dict]:
    etichete = {
        "delta_g": "αc — unghi total la centru (g)",
        "delta_total_g": "αc — unghi total la centru (g)",
        "U_g": "U — unghi la vârf (g)",
        "delta_arc_central_g": "α′c — unghiul arcului intermediar (g)",
        "C_arc_central_m": "C′ — lungimea arcului intermediar (m)",
        "p_m": "Δ — strămutarea cercului (m)",
        "delta_m": "Δ — strămutarea cercului (m)",
        "k_m": "x′₀ (k) — abscisa centrului cercului (m)",
        "T_total_m": "T (OiV) — tangenta totală (m)",
        "B_total_m": "B — bisectoarea totală (m)",
        "delta1": "δ₁ — strămutare, clotoidă de bază",
    }

    def fmt(value: Any) -> str:
        if value is None:
            return "—"
        if isinstance(value, bool):
            return "Da" if value else "Nu"
        if isinstance(value, float):
            return f"{value:.6f}" if math.isfinite(value) else str(value)
        return str(value)

    return [{"Element": etichete.get(key, key), "Valoare": fmt(value)} for key, value in values.items()]


def csv_table_bytes(rows: list[dict]) -> bytes:
    if not rows:
        return b""
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def html_document(
    tables: dict[str, list[dict]],
    mode: str,
    meta_by_table: dict[str, dict[str, Any]],
    svg_markup: str,
) -> str:
    body_tables = "".join(
        render_html(name, rows, mode, meta=meta_by_table.get(name))
        for name, rows in tables.items()
    )
    return (
        '<!DOCTYPE html><html lang="ro"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>Detaliu și tabele de trasare</title>"
        "<style>body{font-family:Arial,Helvetica,sans-serif;margin:20px;background:#fff;color:#111827;}"
        ".svg-box{margin:16px 0 24px;}</style></head><body>"
        f'<div class="svg-box">{svg_markup}</div>'
        + body_tables
        + "</body></html>"
    )


def as_archive(
    summary: dict,
    tables: dict[str, list[dict]],
    mode: str,
    meta_by_table: dict[str, dict[str, Any]],
    svg_markup: str,
    xlsx_bytes: bytes,
) -> bytes:
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, mode="w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("tabele_trasare.xlsx", xlsx_bytes)
        z.writestr("detaliu_trasare.svg", svg_markup.encode("utf-8"))
        z.writestr("raport_trasare.html", html_document(tables, mode, meta_by_table, svg_markup).encode("utf-8"))
        z.writestr("rezultate.json", json.dumps(summary, ensure_ascii=False, indent=2, default=str))
        for name, rows in tables.items():
            z.writestr(f"{name}.csv", csv_table_bytes(rows))
    return raw.getvalue()


st.set_page_config(page_title="Calculator curbe rutiere", page_icon="📐", layout="wide")
st.title("Calculator curbe rutiere")
st.caption("Motor analitic v2.0 · Conform Seminar S6 (Diaconu, Dicu & Răcănel) · Unghiuri în grade centezimale (g) · Lungimi în metri")

mode = st.radio(
    "Tipul racordării",
    [
        "CLC (Clotoidă – Arc – Clotoidă)",
        "Arc de cerc",
        "CC (Clotoidă – Clotoidă)",
        "Clotoidă simplă",
    ],
    horizontal=True,
)

col_opt1, col_opt2, col_opt3 = st.columns([2, 1.5, 1.5])
with col_opt1:
    mod_puncte = st.radio(
        "Determinarea picheților",
        ["Automat — Anexa I (școală)", "Automat — Analitic continuu", "Manual"],
        horizontal=True,
    )
with col_opt2:
    if mode != "Clotoidă simplă":
        tip_unghi = st.radio(
            "Unghi introdus",
            ["αc — unghi la centru (g)", "U — unghi la vârf (g)"],
            horizontal=True,
        )
    else:
        tip_unghi = None
with col_opt3:
    if mode in {"CLC (Clotoidă – Arc – Clotoidă)", "Arc de cerc"}:
        jumatate_arc = st.checkbox("Jumătate de arc (până la B, conform S6)", value=True)
    else:
        jumatate_arc = True

with st.form("parameters"):
    c1, c2, c3 = st.columns(3)
    with c1:
        default_R = 40.0 if mode.startswith("CLC") else (185.0 if mode == "Arc de cerc" else 60.0)
        R = st.number_input("Raza R (m)", min_value=0.001, value=default_R, step=1.0, format="%.4f")

    if mode in {"CLC (Clotoidă – Arc – Clotoidă)", "Clotoidă simplă"}:
        with c2:
            default_L = 28.12 if mode.startswith("CLC") else 36.0
            L = st.number_input("Lungimea clotoidei L (m)", min_value=0.001, value=default_L, step=1.0, format="%.4f")
    else:
        L = None

    if mode != "Clotoidă simplă":
        with c3:
            if tip_unghi and tip_unghi.startswith("U"):
                default_U = 164.8758 if mode == "Arc de cerc" else 106.0344
                unghi_val = st.number_input(
                    "Unghiul la vârf U (g)",
                    min_value=0.001,
                    max_value=199.999,
                    value=default_U,
                    format="%.4f",
                )
            else:
                default_ac = 35.1242 if mode == "Arc de cerc" else 93.9656
                max_ac = 199.999 if mode.startswith("CC") else 399.999
                unghi_val = st.number_input(
                    "Unghiul total la centru αc (g)",
                    min_value=0.001,
                    max_value=max_ac,
                    value=default_ac,
                    format="%.4f",
                )
    else:
        unghi_val = None

    if mod_puncte == "Manual":
        m1, m2 = st.columns(2)
        with m1:
            n_cl_manual = int(st.number_input("Nr. intervale pe clotoidă", min_value=1, max_value=200, value=6, step=1))
        with m2:
            n_arc_manual = int(st.number_input("Nr. intervale pe arc", min_value=1, max_value=200, value=4, step=1))
    else:
        n_cl_manual = None
        n_arc_manual = None

    submit = st.form_submit_button("Calculează și generează graficul", use_container_width=True)

if submit:
    try:
        summary: dict[str, Any] = {}
        tables: dict[str, list[dict]] = {}
        meta_by_table: dict[str, dict[str, Any]] = {}

        if unghi_val is not None:
            if tip_unghi and tip_unghi.startswith("U"):
                U_g: float | None = float(unghi_val)
                delta = engine.delta_din_U(U_g)
            else:
                delta = float(unghi_val)
                U_g = (200.0 - delta) if delta < 200.0 else None
        else:
            delta = None
            U_g = None

        cl_mod = "anexa1" if mod_puncte.startswith("Automat — Anexa I") else "analitic"
        mod_arc = "jumatate" if jumatate_arc else "complet"

        if mode == "Arc de cerc":
            assert delta is not None
            rad = engine.gon_to_rad(delta)
            C_total = R * rad
            summary = {
                "tip": mode,
                "R_m": R,
                "U_g": U_g,
                "delta_g": delta,
                "alpha_c_rad": rad,
                "tangenta_T_m": R * math.tan(rad / 2.0) if delta < 200.0 else None,
                "bisectoare_B_m": R * (1.0 / math.cos(rad / 2.0) - 1.0) if delta < 200.0 else None,
                "coarda_m": 2.0 * R * math.sin(rad / 2.0),
                "lungime_arc_C_m": C_total,
            }
            n_half = engine.numar_intervale_arc(R, C_total)
            n_arc = n_arc_manual if n_arc_manual is not None else (n_half if mod_arc == "jumatate" else 2 * n_half)
            arc_pts = engine.tabel_arc_cerc_simplu(R, delta, n_arc, mod_arc=mod_arc)
            tables["arc_cerc"] = [asdict(p) for p in arc_pts]
            if mod_arc == "complet" and n_arc % 2 == 0:
                tables["arc_cerc"][n_arc // 2]["pichet"] = "B"
            side_items: list[tuple[str, Any, int]] = [
                ("Numărul de picheți n =", n_arc, 0),
                ("R (m) =", R, 2),
            ]
            if U_g is not None:
                side_items.append(("U (g) =", U_g, 4))
            side_items.extend([
                ("αc (g) =", delta, 4),
                ("αc (rad) =", rad, 5),
            ])
            meta_by_table["arc_cerc"] = {
                "heading": "Curbă — Arc de cerc",
                "C_total_m": C_total,
                "side_items": side_items,
            }

        elif mode == "CLC (Clotoidă – Arc – Clotoidă)":
            assert L is not None and delta is not None
            pozitii = (
                engine.pozitii_automate_clotoida(R, L, mod=cl_mod)
                if n_cl_manual is None
                else None
            )
            n_cl = (len(pozitii) - 1) if pozitii is not None else n_cl_manual
            assert n_cl is not None
            main = engine.caz1_clc_simetrica(delta, R, L, n=n_cl)
            C_central = float(main["C_arc_central_m"])
            n_half_arc = engine.numar_intervale_arc(R, C_central)
            n_arc = (
                n_arc_manual
                if n_arc_manual is not None
                else (n_half_arc if mod_arc == "jumatate" else 2 * n_half_arc)
            )
            summary = engine.elemente_anexe(R_m=R, L_m=L, delta_g=delta)
            summary["geometrie_CLC"] = {k: v for k, v in main.items() if k != "tabel_clotoida"}
            tables["clotoida_intrare"] = [
                asdict(p) for p in engine.tabel_trasare(R, L, n_cl, distante_m=pozitii)
            ]
            tables["arc_central_Oi_0_0"] = [
                asdict(p)
                for p in engine.tabel_arc_central_clc(
                    R, L, delta, n_arc, mod_arc=mod_arc, eticheta_capat="Hi"
                )
            ]
            alfa0_g = float(main["alfa0_g"])
            meta_by_table["clotoida_intrare"] = {
                "heading": "Curbă — Clotoidă",
                "capat_label": "Hi",
                "origine_label": "Oi",
            }
            meta_by_table["arc_central_Oi_0_0"] = {
                "heading": "Curbă — Arc de cerc intermediar",
                "capat_label": "Hi",
                "origine_label": "Oi",
                "side_items": [
                    ("α₀ (g c cc) =", alfa0_g, 4),
                    ("α′c (g) =", float(main["delta_arc_central_g"]), 4),
                    ("n =", n_arc, 0),
                    ("R (m) =", R, 2),
                    ("α₀ (rad) =", engine.gon_to_rad(alfa0_g), 6),
                    ("C′ total (m) =", C_central, 2),
                ],
            }

        elif mode == "CC (Clotoidă – Clotoidă)":
            assert delta is not None
            U_cc = 200.0 - delta
            cc_res = engine.caz2_ll_simetrica(U_cc, R)
            L_calc = float(cc_res["L_fiecare_m"])
            pozitii = (
                engine.pozitii_automate_clotoida(R, L_calc, mod=cl_mod)
                if n_cl_manual is None
                else None
            )
            n_cl = (len(pozitii) - 1) if pozitii is not None else n_cl_manual
            assert n_cl is not None
            summary = engine.elemente_anexe(R_m=R, L_m=L_calc)
            summary["geometrie_CC"] = {k: v for k, v in cc_res.items() if k != "tabel_clotoida"}
            tables["clotoida"] = [
                asdict(p) for p in engine.tabel_trasare(R, L_calc, n_cl, distante_m=pozitii)
            ]
            meta_by_table["clotoida"] = {
                "heading": "Curbă — Clotoidă (Racordare CC simetrică)",
                "capat_label": "H",
                "origine_label": "Oi",
                "side_items": [
                    ("R (m) =", R, 2),
                    ("U (g) =", U_cc, 4),
                    ("αc (g) =", delta, 4),
                    ("α₀ (g) =", float(cc_res["alfa0_g"]), 4),
                    ("L (m) =", L_calc, 2),
                    ("T = OiV (m) =", float(cc_res["T_total_m"]), 2),
                ],
            }

        elif mode == "Clotoidă simplă":
            assert L is not None
            summary = engine.elemente_anexe(R_m=R, L_m=L)
            pozitii = (
                engine.pozitii_automate_clotoida(R, L, mod=cl_mod)
                if n_cl_manual is None
                else None
            )
            n_cl = (len(pozitii) - 1) if pozitii is not None else n_cl_manual
            assert n_cl is not None
            tables["clotoida"] = [
                asdict(p) for p in engine.tabel_trasare(R, L, n_cl, distante_m=pozitii)
            ]
            real = summary["clotoida_reala"]
            meta_by_table["clotoida"] = {
                "heading": "Curbă — Clotoidă",
                "capat_label": "Hi",
                "origine_label": "Oi",
                "side_items": [
                    ("R (m) =", R, 2),
                    ("L (m) =", L, 2),
                    ("α₀ (g) =", float(real["alfa0_g"]), 4),
                    ("x′₀ (m) =", float(real["k_m"]), 2),
                    ("Δ (m) =", float(real["p_m"]), 3),
                ],
            }

        first_meta = next(iter(meta_by_table.values()), {})
        svg_markup = render_trasare_svg(
            mode,
            summary,
            tables,
            capat_label=first_meta.get("capat_label", "Hi"),
            origine_label=first_meta.get("origine_label", "Oi"),
        )
        xlsx_bytes = build_excel_bytes(mode, summary, tables, meta_by_table)

        st.session_state["result"] = {
            "mode": mode,
            "summary": summary,
            "tables": tables,
            "meta": meta_by_table,
            "svg": svg_markup,
            "xlsx": xlsx_bytes,
        }

    except (ValueError, ArithmeticError, OverflowError) as exc:
        st.error(str(exc))

result = st.session_state.get("result")
if result is not None:
    saved_mode = result["mode"]
    summary = result["summary"]
    tables = result["tables"]
    meta_by_table = result["meta"]
    svg_markup = result["svg"]
    xlsx_bytes = result["xlsx"]

    st.subheader("Detaliu grafic de trasare")
    st.markdown(svg_markup, unsafe_allow_html=True)

    st.subheader("Tabele de trasare")
    for name, rows in tables.items():
        heading = meta_by_table.get(name, {}).get("heading", name.replace("_", " "))
        with st.expander(f"{heading} ({len(rows)} picheți)", expanded=True):
            st.markdown(
                render_html(name, rows, saved_mode, meta=meta_by_table.get(name)),
                unsafe_allow_html=True,
            )

    d1, d2, d3 = st.columns(3)
    with d1:
        st.download_button(
            "Descarcă Excel (.xlsx) — format planșă",
            data=xlsx_bytes,
            file_name="tabele_trasare.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
    with d2:
        st.download_button(
            "Descarcă graficul de trasare (.svg)",
            data=svg_markup.encode("utf-8"),
            file_name="detaliu_trasare.svg",
            mime="image/svg+xml",
            use_container_width=True,
        )
    with d3:
        st.download_button(
            "Descarcă pachet complet (.zip)",
            data=as_archive(summary, tables, saved_mode, meta_by_table, svg_markup, xlsx_bytes),
            file_name="elemente_trasare_curbe.zip",
            mime="application/zip",
            use_container_width=True,
        )

    st.subheader("Elemente principale")
    if saved_mode == "Arc de cerc":
        dataframe(as_rows(summary))
    else:
        if "geometrie_CLC" in summary:
            with st.expander("Racordare CLC", expanded=True):
                dataframe(as_rows(summary["geometrie_CLC"]))
        if "geometrie_CC" in summary:
            with st.expander("Racordare CC (Clotoidă – Clotoidă)", expanded=True):
                dataframe(as_rows(summary["geometrie_CC"]))
        with st.expander("Clotoida reală", expanded=True):
            dataframe(as_rows(summary["clotoida_reala"]))
        with st.expander("Anexa I — clotoida de bază (A = 1)", expanded=False):
            dataframe(as_rows(summary["clotoida_baza_A_1"]))
        with st.expander("Anexa II — rapoarte independente de A", expanded=False):
            dataframe(as_rows(summary["rapoarte_anexa_II"]))
