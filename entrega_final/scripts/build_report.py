#!/usr/bin/env python3
"""
Gera o relatório final completo do trabalho IOAD em formato SOBRAPO (<= 12 páginas,
fonte 11pt, prosa acadêmica sem excesso de listas, tabela obrigatória completa,
declaração de uso de IA e referências) diretamente em PDF via Chrome Headless.

Saídas:
  - Relatorio_IOAD_SOBRAPO.pdf  (relatório final pronto para entrega)
  - build/relatorio_sobrapo.html (fonte HTML usada na renderização)
"""

from __future__ import annotations

import base64
import json
import statistics
import subprocess
from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np


CHROME_PATHS = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]


def load_all_metrics(root: Path):
    insts = [
        "synth_small_15",
        "synth_small_25",
        "synth_small_40",
        "synth_med_100",
        "synth_med_200",
        "synth_large_300",
        "synth_large_500",
    ]
    rows = []
    for name in insts:
        m_data = json.load((root / "results" / f"{name}_milp.json").open(encoding="utf-8"))
        f1 = m_data["F1"]
        f2 = m_data.get("F2_LP", {})
        src_dir = (root / "results_30s") if name == "synth_large_500" else (root / "results")

        var_stats = {}
        for var in ["SA_ref", "SA_reheat"]:
            ds = [json.load((src_dir / f"{name}_{var}_rep{r}.json").open(encoding="utf-8")) for r in range(3)]
            costs = [d["best_exact_cost"] for d in ds]
            var_stats[var] = {
                "init0": ds[0]["init_exact_cost"],
                "best": min(costs),
                "mean": statistics.mean(costs),
                "std": statistics.stdev(costs),
                "t_best": statistics.mean(d["time_to_best"] for d in ds),
                "t_tot": statistics.mean(d["total_time"] for d in ds),
                "tau": statistics.mean(d["discrepancy"]["kendall_tau"] for d in ds),
                "disc": sum(1 for d in ds if d["discrepancy"]["best_exact_rank_in_f_tilde"] > 1),
                "jumps": statistics.mean(d["total_jumps"] for d in ds),
                "dps": statistics.mean(d["dp_evaluations"] for d in ds),
            }

        si = var_stats["SA_ref"]["init0"]
        sf = min(var_stats["SA_ref"]["best"], var_stats["SA_reheat"]["best"])
        milp_sol = f1["best_cost"]
        bkv = min(sf, milp_sol)
        # Melhoria e desvio respeitando o sentido de MINIMIZAÇÃO
        imp_pct = 100.0 * (si - sf) / si
        dev_pct = 100.0 * (sf - bkv) / bkv

        # Tempo reportado na tabela principal: tempo médio da variante que atingiu SF
        # (ou SA_reheat quando ela melhorou SF, caso de n=300; SA_ref caso contrário)
        best_var = "SA_reheat" if var_stats["SA_reheat"]["best"] < var_stats["SA_ref"]["best"] else "SA_ref"

        rows.append({
            "name": name,
            "n": m_data["n"],
            "m": m_data["m"],
            "B": m_data["B"],
            "si": si,
            "sf": sf,
            "bkv": bkv,
            "imp_pct": imp_pct,
            "dev_pct": dev_pct,
            "t_sa": var_stats[best_var]["t_tot"],
            "t_sa_best": var_stats[best_var]["t_best"],
            "milp_sol": milp_sol,
            "milp_bnd": f1["best_bound"],
            "milp_gap_pct": 100.0 * f1["gap"],
            "milp_time": f1["milp_time"],
            "lp_f1": f1["lp_f1"],
            "lp_f2": f2.get("lp_f2"),
            "f2_cuts": f2.get("cuts_added"),
            "f2_time": f2.get("total_time"),
            "ref": var_stats["SA_ref"],
            "reh": var_stats["SA_reheat"],
        })
    return rows


def generate_consistent_30s_figures(rows: list, out_dir: Path):
    """Gera os 3 gráficos totalmente consistentes com o protocolo unificado (30s)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Segoe UI", "Arial"]
    plt.rcParams["axes.unicode_minus"] = False

    C_BG = "#FFFFFF"
    C_DARK = "#0F172A"
    C_MUTED = "#475569"
    C_INIT = "#94A3B8"
    C_SA = "#0D9488"
    C_BLUE = "#2563EB"
    C_CORAL = "#E11D48"
    C_REHEAT = "#059669"

    ns = [r["n"] for r in rows]
    labels = [f"n={n}" for n in ns]
    x = np.arange(len(ns))

    def make_ax():
        fig, ax = plt.subplots(figsize=(7.6, 3.45), dpi=220, facecolor=C_BG)
        fig.subplots_adjust(left=0.095, right=0.975, top=0.90, bottom=0.145)
        ax.set_facecolor("#FFFFFF")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#CBD5E1")
        ax.spines["bottom"].set_color("#CBD5E1")
        ax.tick_params(colors="#334155", labelsize=9.2)
        ax.yaxis.grid(True, linestyle="--", linewidth=0.65, alpha=0.55, color="#CBD5E1")
        ax.set_axisbelow(True)
        return fig, ax

    # Figura 1: Qualidade do SA (30s) vs Chute Inicial
    p1 = out_dir / "fig1_qualidade_30s.png"
    fig, ax = make_ax()
    init_dev = [100.0 * (r["si"] - r["bkv"]) / r["bkv"] for r in rows]
    sa_dev = [r["dev_pct"] for r in rows]
    w = 0.37
    b1 = ax.bar(x - w / 2, init_dev, width=w, color=C_INIT, label="Solução inicial — Chu–Liu/Edmonds (SI)", zorder=3)
    b2 = ax.bar(x + w / 2, sa_dev, width=w, color=C_SA, label="Melhor solução do SA (SF, limite 30s)", zorder=3)
    for b, v in zip(b1, init_dev):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.35, f"{v:.1f}%", ha="center", va="bottom",
                fontsize=8.3, color="#475569", fontweight="bold")
    for b, v in zip(b2, sa_dev):
        lbl = f"{v:.2f}%" if v > 0 else "0%"
        ax.text(b.get_x() + b.get_width() / 2, v + 0.35, lbl, ha="center", va="bottom",
                fontsize=8.3, color="#0F766E", fontweight="bold")
    ax.annotate(
        "n=500 congelou em 13,3s:\ncaiu de 3,76% (em 8s) para 0,39%",
        xy=(x[-1] + w / 2, sa_dev[-1] + 1.65),
        xytext=(x[-1] + 0.36, 11.4),
        fontsize=8.3, fontweight="bold", color="#065F46", ha="right",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#D1FAE5", edgecolor="#10B981", lw=1.0),
        arrowprops=dict(arrowstyle="->", color="#059669", lw=1.3, connectionstyle="arc3,rad=0.14"),
        zorder=6,
    )
    ax.set_ylabel("Desvio acima do BKV (%)", fontsize=9.5, fontweight="bold", color="#334155")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_xlim(-0.55, len(ns) - 0.35)
    ax.set_ylim(0, 26.2)
    ax.legend(loc="upper left", frameon=True, facecolor="#FFFFFF", edgecolor="#E2E8F0", fontsize=8.5)
    fig.savefig(p1, dpi=220, facecolor=C_BG)
    plt.close(fig)

    # Figura 2: Arquivo Elite + Kendall tau (dados 30s)
    p2 = out_dir / "fig2_elite_discrepancia.png"
    fig, ax = make_ax()
    tau_vals = [0.5 * (r["ref"]["tau"] + r["reh"]["tau"]) for r in rows]
    disc_vals = [r["ref"]["disc"] for r in rows]
    cols = [C_CORAL if d > 0 else C_BLUE for d in disc_vals]
    bars = ax.bar(x, tau_vals, width=0.56, color=cols, alpha=0.9, zorder=3)
    ax.axhline(1.0, color="#64748B", linestyle=":", linewidth=1.3, zorder=2)
    ax.text(len(ns) - 0.48, 1.025, "Ordenação perfeita (τ = 1,0)", ha="right",
            fontsize=8.3, color="#64748B", fontweight="bold")
    for b, tau, d in zip(bars, tau_vals, disc_vals):
        cx = b.get_x() + b.get_width() / 2
        ax.text(cx, tau - 0.06, f"{tau:.2f}", ha="center", va="top",
                fontsize=8.8, color="#FFFFFF", fontweight="bold")
        if d > 0:
            ax.text(cx, tau + 0.032, f"{d}/3", ha="center", va="bottom",
                    fontsize=8.5, fontweight="bold", color="#9F1239",
                    bbox=dict(boxstyle="round,pad=0.20", facecolor="#FFE4E6", edgecolor="#FB7185", lw=0.9))
        else:
            ax.text(cx, tau + 0.006, "0/3", ha="center", va="bottom", fontsize=7.6, color="#475569")
    p_disc = mpatches.Patch(color=C_CORAL, alpha=0.9, label="Discrepância 2/3 (melhor exata ≠ #1 segundo f̃)")
    p_ok = mpatches.Patch(color=C_BLUE, alpha=0.9, label="Sem discrepância no topo (0/3)")
    ax.legend(handles=[p_disc, p_ok], loc="upper left", frameon=True,
              facecolor="#FFFFFF", edgecolor="#E2E8F0", fontsize=8.3)
    ax.set_ylabel("Correlação de Ranking (τ de Kendall)", fontsize=9.5, fontweight="bold", color="#334155")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 1.32)
    fig.savefig(p2, dpi=220, facecolor=C_BG)
    plt.close(fig)

    # Figura 3: Efeito do Reaquecimento (n=40, 100, 200, 300, 500)
    p3 = out_dir / "fig3_reaquecimento.png"
    fig, ax = make_ax()
    sub = [r for r in rows if r["n"] >= 40]
    x3 = np.arange(len(sub))
    w3 = 0.35
    ref_m = [100.0 * (r["ref"]["mean"] - r["bkv"]) / r["bkv"] for r in sub]
    ref_s = [100.0 * r["ref"]["std"] / r["bkv"] for r in sub]
    reh_m = [100.0 * (r["reh"]["mean"] - r["bkv"]) / r["bkv"] for r in sub]
    reh_s = [100.0 * r["reh"]["std"] / r["bkv"] for r in sub]

    b_ref = ax.bar(x3 - w3 / 2, ref_m, width=w3, color="#3B82F6", alpha=0.88,
                   yerr=[[min(m, s) for m, s in zip(ref_m, ref_s)], ref_s], capsize=4.5,
                   error_kw=dict(ecolor="#1E3A8A", lw=1.4, capthick=1.4),
                   label="SA Referência (sem reaquecimento)", zorder=3)
    b_reh = ax.bar(x3 + w3 / 2, reh_m, width=w3, color=C_REHEAT, alpha=0.92,
                   yerr=[[min(m, s) for m, s in zip(reh_m, reh_s)], reh_s], capsize=4.5,
                   error_kw=dict(ecolor="#064E3B", lw=1.4, capthick=1.4),
                   label="SA Reaquecimento (até 5 reinícios)", zorder=3)
    for b, m, s in zip(b_ref, ref_m, ref_s):
        ax.text(b.get_x() + b.get_width() / 2, m + s + 0.025, f"{m:.2f}%", ha="center", va="bottom",
                fontsize=8.2, color="#1D4ED8", fontweight="bold")
    for b, m, s in zip(b_reh, reh_m, reh_s):
        ax.text(b.get_x() + b.get_width() / 2, m + s + 0.025, f"{m:.2f}%", ha="center", va="bottom",
                fontsize=8.2, color="#047857", fontweight="bold")
    ax.annotate(
        "Em n=300, DP caiu 80%\n(111,4 → 22,5)",
        xy=(x3[3] + w3 / 2, reh_m[3] + reh_s[3] + 0.11),
        xytext=(x3[3] + 0.58, 1.24),
        fontsize=8.2, fontweight="bold", color="#065F46", ha="center",
        bbox=dict(boxstyle="round,pad=0.32", facecolor="#D1FAE5", edgecolor="#10B981", lw=1.0),
        arrowprops=dict(arrowstyle="->", color="#059669", lw=1.3, connectionstyle="arc3,rad=0.14"),
        zorder=6,
    )
    ax.set_ylabel("Desvio Médio p/ BKV (%) ± 1 DP", fontsize=9.5, fontweight="bold", color="#334155")
    ax.set_xticks(x3)
    ax.set_xticklabels([f"n={r['n']}" for r in sub])
    ax.set_xlim(-0.55, len(sub) - 0.35)
    ax.set_ylim(0, 1.48)
    ax.legend(loc="upper left", frameon=True, facecolor="#FFFFFF", edgecolor="#E2E8F0", fontsize=8.5)
    fig.savefig(p3, dpi=220, facecolor=C_BG)
    plt.close(fig)

    return p1, p2, p3


def img_to_data_uri(path: Path) -> str:
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def fmt_int(v: int | float) -> str:
    return f"{int(round(v)):,}".replace(",", ".")


def fmt_dec(v: float, d: int = 2) -> str:
    return f"{v:,.{d}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def build_html(rows: list, fig1: Path, fig2: Path, fig3: Path) -> str:
    # Tabela 1: Tabela obrigatória completa
    t1_rows = []
    for r in rows:
        t1_rows.append(
            f"<tr>"
            f"<td class='left'><code>{r['name']}</code></td>"
            f"<td>{r['n']}</td>"
            f"<td>{fmt_int(r['m'])}</td>"
            f"<td>{fmt_int(r['si'])}</td>"
            f"<td><b>{fmt_int(r['sf'])}</b></td>"
            f"<td>{fmt_int(r['bkv'])}</td>"
            f"<td>{fmt_dec(r['imp_pct'], 2)}%</td>"
            f"<td>{fmt_dec(r['dev_pct'], 3)}%</td>"
            f"<td>{fmt_dec(r['t_sa'], 2)}</td>"
            f"<td>{fmt_int(r['milp_sol'])}</td>"
            f"<td>{fmt_dec(r['milp_bnd'], 1)}</td>"
            f"<td>{fmt_dec(r['milp_gap_pct'], 3)}%</td>"
            f"<td>{fmt_dec(r['milp_time'], 2)}</td>"
            f"</tr>"
        )
    avg_imp = statistics.mean(r["imp_pct"] for r in rows)
    avg_dev = statistics.mean(r["dev_pct"] for r in rows)
    avg_tsa = statistics.mean(r["t_sa"] for r in rows)
    avg_tmilp = statistics.mean(r["milp_time"] for r in rows)
    t1_rows.append(
        f"<tr class='summary-row'>"
        f"<td class='left' colspan='6'><b>Média aritmética nas 7 instâncias</b></td>"
        f"<td><b>{fmt_dec(avg_imp, 2)}%</b></td>"
        f"<td><b>{fmt_dec(avg_dev, 3)}%</b></td>"
        f"<td><b>{fmt_dec(avg_tsa, 2)}</b></td>"
        f"<td colspan='3'></td>"
        f"<td><b>{fmt_dec(avg_tmilp, 2)}</b></td>"
        f"</tr>"
    )

    # Tabela 2: SA_ref vs SA_reheat + discrepância elite
    t2_rows = []
    for r in rows:
        t2_rows.append(
            f"<tr>"
            f"<td class='left'><code>{r['name']}</code></td>"
            f"<td>{fmt_int(r['ref']['best'])}</td>"
            f"<td>{fmt_dec(r['ref']['mean'], 1)} &plusmn; {fmt_dec(r['ref']['std'], 1)}</td>"
            f"<td>{fmt_dec(r['ref']['t_best'], 2)} / {fmt_dec(r['ref']['t_tot'], 2)}</td>"
            f"<td>{fmt_int(r['reh']['best'])}</td>"
            f"<td>{fmt_dec(r['reh']['mean'], 1)} &plusmn; {fmt_dec(r['reh']['std'], 1)}</td>"
            f"<td>{fmt_dec(r['reh']['t_best'], 2)} / {fmt_dec(r['reh']['t_tot'], 2)}</td>"
            f"<td>{fmt_dec(0.5 * (r['ref']['tau'] + r['reh']['tau']), 3)}</td>"
            f"<td>{r['ref']['disc']}/3</td>"
            f"</tr>"
        )

    # Tabela 3: Comparação LP (F1) vs LP (F2)
    t3_rows = []
    for r in rows:
        if r["lp_f2"] is not None:
            gap1 = r["milp_sol"] - r["lp_f1"]
            gap2 = r["milp_sol"] - r["lp_f2"]
            closed = 100.0 * (gap1 - gap2) / gap1 if gap1 > 0 else 0.0
            t3_rows.append(
                f"<tr>"
                f"<td class='left'><code>{r['name']}</code></td>"
                f"<td>{r['n']}</td>"
                f"<td>{fmt_int(r['m'])}</td>"
                f"<td>{fmt_int(r['B'])}</td>"
                f"<td>{fmt_dec(r['lp_f1'], 2)}</td>"
                f"<td><b>{fmt_dec(r['lp_f2'], 2)}</b></td>"
                f"<td>{fmt_int(r['milp_sol'])}</td>"
                f"<td>{r['f2_cuts']}</td>"
                f"<td><b>{fmt_dec(closed, 1)}%</b></td>"
                f"</tr>"
            )

    u1 = img_to_data_uri(fig1)
    u2 = img_to_data_uri(fig2)
    u3 = img_to_data_uri(fig3)

    html = r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<title>Relatório Final — IOAD (Simulated Annealing e Programação Inteira Mista)</title>
<style>
  @page {
    size: A4 portrait;
    margin: 2.0cm 2.0cm 2.0cm 2.0cm;
    @bottom-center {
      content: counter(page);
      font-family: "Times New Roman", Georgia, serif;
      font-size: 10pt;
      color: #222;
    }
  }
  @page :first {
    @bottom-center {
      content: counter(page);
    }
  }

  body {
    font-family: "Times New Roman", Georgia, serif;
    font-size: 11pt;
    line-height: 1.31;
    color: #111111;
    margin: 0;
    padding: 0;
    text-align: justify;
    hyphens: auto;
  }

  .header {
    text-align: center;
    margin-bottom: 14pt;
    padding-bottom: 8pt;
    border-bottom: 1pt solid #333;
  }
  .header .course {
    font-size: 10pt;
    letter-spacing: 0.4pt;
    text-transform: uppercase;
    color: #333;
    margin-bottom: 5pt;
  }
  .header h1 {
    font-size: 14.5pt;
    line-height: 1.25;
    margin: 4pt 0 8pt 0;
    font-weight: bold;
    color: #000;
  }
  .header .authors {
    font-size: 11pt;
    font-weight: bold;
    margin: 3pt 0;
  }
  .header .affil {
    font-size: 10pt;
    font-style: italic;
    color: #333;
    margin: 2pt 0;
  }

  .abstract-box {
    margin: 10pt 12pt 12pt 12pt;
    padding: 8pt 12pt;
    background: #F8F9FA;
    border-left: 2.5pt solid #1E3A5F;
    font-size: 10.3pt;
    line-height: 1.32;
  }
  .abstract-box p {
    margin: 0 0 5pt 0;
    text-indent: 0;
  }
  .abstract-box p:last-child {
    margin-bottom: 0;
  }

  h2 {
    font-size: 12.2pt;
    font-weight: bold;
    margin: 13pt 0 5pt 0;
    color: #000;
    page-break-after: avoid;
    break-after: avoid;
  }
  h3 {
    font-size: 11pt;
    font-weight: bold;
    margin: 9pt 0 3.5pt 0;
    color: #111;
    page-break-after: avoid;
    break-after: avoid;
  }

  p {
    margin: 0 0 6pt 0;
    text-indent: 1.25em;
  }
  p.noindent {
    text-indent: 0;
  }

  /* Equações matemáticas estilo LaTeX */
  .eq-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin: 6pt 0 6pt 16pt;
    page-break-inside: avoid;
    break-inside: avoid;
  }
  .eq-expr {
    flex: 1;
    text-align: center;
    font-size: 11pt;
  }
  .eq-num {
    width: 34pt;
    text-align: right;
    font-size: 10.5pt;
    color: #222;
  }

  .math-block {
    margin: 7pt 0 8pt 0;
    width: 100%;
    border-collapse: collapse;
    page-break-inside: avoid;
    break-inside: avoid;
  }
  .math-block td {
    border: none;
    padding: 2.2pt 4pt;
    vertical-align: middle;
    font-size: 10.8pt;
  }
  .math-block .m-op {
    width: 44pt;
    text-align: right;
    padding-right: 10pt;
  }
  .math-block .m-eq {
    text-align: left;
  }
  .math-block .m-quant {
    text-align: left;
    padding-left: 16pt;
    white-space: nowrap;
  }
  .math-block .m-num {
    width: 30pt;
    text-align: right;
  }

  .m { font-style: italic; }
  .sum { font-size: 13pt; vertical-align: -1pt; font-style: normal; }
  sub, sup { font-size: 74%; line-height: 0; }
  code {
    font-family: "Consolas", "Courier New", monospace;
    font-size: 9.2pt;
    background: #F1F5F9;
    padding: 0.5pt 2.5pt;
    border-radius: 2pt;
  }

  /* Caixa de pseudocódigo estilo LaTeX algorithm2e / algorithmic */
  .algo-box {
    margin: 9pt 0 10pt 0;
    border-top: 1.4pt solid #111;
    border-bottom: 1.4pt solid #111;
    padding: 4pt 6pt 6pt 6pt;
    background: #FCFCFD;
    page-break-inside: avoid;
    break-inside: avoid;
    font-size: 10pt;
    line-height: 1.32;
  }
  .algo-title {
    font-weight: bold;
    border-bottom: 0.7pt solid #444;
    padding-bottom: 3pt;
    margin-bottom: 4pt;
  }
  .algo-line {
    display: flex;
    margin: 0.8pt 0;
    text-align: left;
  }
  .algo-ln {
    width: 18pt;
    color: #555;
    font-size: 8.8pt;
    text-align: right;
    padding-right: 7pt;
    flex-shrink: 0;
  }
  .algo-code {
    flex: 1;
  }
  .kw { font-weight: bold; }

  /* Tabelas acadêmicas booktabs */
  .table-wrap {
    margin: 9pt 0 10pt 0;
    page-break-inside: avoid;
    break-inside: avoid;
  }
  .table-caption {
    font-size: 9.8pt;
    text-align: center;
    margin-bottom: 4pt;
    color: #111;
  }
  table.academic {
    width: 100%;
    border-collapse: collapse;
    font-size: 8.7pt;
    line-height: 1.25;
  }
  table.academic thead th {
    border-top: 1.3pt solid #111;
    border-bottom: 0.8pt solid #111;
    padding: 3.5pt 3pt;
    text-align: right;
    font-weight: bold;
    background: #F8FAFC;
  }
  table.academic thead th.left,
  table.academic tbody td.left {
    text-align: left;
  }
  table.academic thead th.center {
    text-align: center;
  }
  table.academic thead tr.group-hdr th {
    border-bottom: 0.5pt solid #777;
    font-size: 8.4pt;
    padding: 2.5pt 3pt;
  }
  table.academic tbody td {
    padding: 2.8pt 3pt;
    text-align: right;
    border-bottom: 0.35pt solid #E2E8F0;
    white-space: nowrap;
  }
  table.academic tbody tr:last-child td {
    border-bottom: 1.3pt solid #111;
  }
  table.academic tbody tr.summary-row td {
    border-top: 0.8pt solid #444;
    background: #F8FAFC;
    padding-top: 3.5pt;
    padding-bottom: 3.5pt;
  }
  table.academic code {
    font-size: 8.1pt;
    background: transparent;
    padding: 0;
  }
  .table-note {
    font-size: 8.6pt;
    color: #444;
    margin-top: 3pt;
    text-align: left;
    line-height: 1.25;
  }

  /* Figuras */
  .fig-wrap {
    margin: 7pt 0 8pt 0;
    text-align: center;
    page-break-inside: avoid;
    break-inside: avoid;
  }
  .fig-wrap img {
    width: 92%;
    max-width: 15.2cm;
    border: 0.5pt solid #E2E8F0;
    border-radius: 2pt;
  }
  .fig-caption {
    font-size: 9.5pt;
    color: #222;
    margin-top: 4pt;
    text-align: center;
  }

  /* Referências */
  .ref-item {
    padding-left: 22pt;
    text-indent: -22pt;
    margin: 0 0 4.5pt 0;
    font-size: 10pt;
    line-height: 1.3;
    text-align: justify;
  }

  .ai-box {
    margin: 8pt 0 10pt 0;
    padding: 7pt 10pt;
    border: 0.7pt solid #94A3B8;
    background: #F8FAFC;
    font-size: 10.2pt;
    line-height: 1.33;
    page-break-inside: avoid;
    break-inside: avoid;
  }
  .ai-box p {
    text-indent: 0;
    margin-bottom: 4pt;
  }
  .ai-box p:last-child {
    margin-bottom: 0;
  }
</style>
</head>
<body>

<div class="header">
  <div class="course">INF05010 — Otimização Combinatória — Trabalho Final (2026/2)</div>
  <h1>Simulated Annealing com Avaliação Incremental por Árvores de Fenwick e Programação Inteira Mista para o Escritório Imperial de Documentos Autênticos (IOAD)</h1>
  <div class="authors">Daniel Gutschwager</div>
  <div class="affil">Instituto de Informática — Universidade Federal do Rio Grande do Sul (UFRGS), Porto Alegre, RS</div>
</div>

<div class="abstract-box">
  <p><b>Resumo:</b> Este trabalho aborda o problema do Escritório Imperial de Documentos Autênticos (IOAD), no qual se busca determinar simultaneamente uma arborescência geradora enraizada em um vértice de origem e um subconjunto de prensas redutoras de custo sujeito a um orçamento limitado. Apresenta-se uma formulação compacta de programação linear inteira mista baseada em fluxo de uma mercadoria, acompanhada de reduções de pré-processamento exatas e de uma comparação teórica e numérica com uma formulação alternativa por cortes dirigidos. Para resolver instâncias de grande porte, propõe-se e implementa-se em C++17 livre de dependências proprietárias uma meta-heurística <i>Simulated Annealing</i> cuja representação decompõe o problema em arborescência e mochila 0-1. Durante a busca, cada movimento de troca de pai é avaliado em tempo <i>O</i>(log <i>m</i>) por meio de duas árvores de Fenwick que implementam um decodificador guloso de prefixo, enquanto um arquivo elite de soluções promissoras tem seu custo exato verificado periodicamente por programação dinâmica. Experimentos em sete instâncias sintéticas cobrindo de 15 a 500 escritórios (até 5.988 permissões), comparados ao solver livre HiGHS e auditados por um verificador independente, demonstram que a meta-heurística reduz em média 13,32% o custo da solução inicial de Chu–Liu/Edmonds, atinge o ótimo provado até <i>n</i> = 40 e permanece a no máximo 0,40% do melhor valor conhecido em todas as instâncias até <i>n</i> = 500.</p>
  <p><b>Palavras-chave:</b> Otimização Combinatória; Arborescência Geradora; Mochila 0-1; Simulated Annealing; Árvore de Fenwick; Programação Inteira Mista.</p>
</div>

<h2>1. Introdução</h2>

<p>O problema do Escritório Imperial de Documentos Autênticos (IOAD) consiste em estruturar uma rede hierárquica de autenticação de documentos a partir de um Arquivo Imperial central, combinando decisões de conectividade dirigida com decisões de investimento sob restrição orçamentária. Em termos de teoria dos grafos, recebe-se um multidígrafo cujos vértices representam <i>n</i> escritórios, com um escritório distinguido <i>q</i> que detém o documento original, e cujos <i>m</i> arcos representam permissões de autenticação disponíveis entre pares de escritórios. Cada permissão possui um custo administrativo integral e pode, opcionalmente, receber uma prensa encantada mediante um custo de instalação dedicado, reduzindo seu custo administrativo enquanto o somatório das instalações respeitar o orçamento global <i>B</i>.</p>

<p>A complexidade combinatória do IOAD emerge precisamente do acoplamento entre duas estruturas clássicas que, isoladamente, admitem algoritmos eficientes. Quando o orçamento para prensas é nulo (<i>B</i> = 0), nenhuma instalação é possível e o problema reduz-se à busca por uma arborescência geradora mínima sobre os custos originais, resolúvel em tempo polinomial pelo algoritmo de Chu–Liu/Edmonds (Chu e Liu, 1965; Edmonds, 1967). No extremo oposto, quando o orçamento é irrestrito, convém instalar prensas em todas as permissões utilizadas e novamente recai-se em uma arborescência geradora mínima, agora sobre os custos reduzidos. Nos regimes intermediários de orçamento, entretanto, a escolha da arborescência define o conjunto de itens disponíveis para um problema da mochila 0-1 (Kellerer et al., 2004), tornando a decisão conjunta fortemente acoplada: arborescências baratas nos custos originais podem oferecer economias de prensas pouco atrativas, ao passo que permissões com grande economia podem exigir desvios estruturais dispendiosos.</p>

<p>O objetivo deste trabalho é desenvolver, documentar e avaliar experimentalmente duas abordagens complementares para o IOAD: um modelo exato de programação linear inteira mista (MILP), utilizado tanto para obter soluções ótimas ou limitantes duais de referência quanto para investigar o fortalecimento da relaxação linear, e uma meta-heurística <i>Simulated Annealing</i> (Kirkpatrick et al., 1983) implementada em C++17 com estruturas de dados especializadas para avaliação incremental logarítmica. O restante deste relatório organiza-se da seguinte forma: a Seção 2 apresenta a formulação matemática compacta, suas reduções exatas e a análise comparativa com a formulação por cortes dirigidos; a Seção 3 detalha a arquitetura algorítmica e a implementação da meta-heurística; a Seção 4 descreve o protocolo experimental, as tabelas de resultados e a análise crítica dos achados; a Seção 5 apresenta as conclusões e trabalhos futuros, seguida pela declaração de uso de inteligência artificial e pelas referências bibliográficas.</p>

<h2>2. Formulação Matemática</h2>

<p>Seja <i>E</i> = {1, &hellip;, <i>n</i>} o conjunto de escritórios, com raiz <i>q</i> &isin; <i>E</i> representando o Arquivo Imperial, e seja <i>P</i> o conjunto das <i>m</i> permissões de autenticação. Como o problema admite permissões paralelas distintas entre o mesmo par ordenado de escritórios, cada permissão <i>p</i> &isin; <i>P</i> é tratada como um objeto individual com origem <i>t</i>(<i>p</i>) &isin; <i>E</i> e destino <i>h</i>(<i>p</i>) &isin; <i>E</i>. Para cada escritório <i>j</i> &isin; <i>E</i>, denota-se por &delta;<sup>&minus;</sup>(<i>j</i>) = {<i>p</i> &isin; <i>P</i> : <i>h</i>(<i>p</i>) = <i>j</i>} o conjunto de permissões incidentes em <i>j</i> e por &delta;<sup>+</sup>(<i>j</i>) = {<i>p</i> &isin; <i>P</i> : <i>t</i>(<i>p</i>) = <i>j</i>} o conjunto de permissões que saem de <i>j</i>. De maneira análoga, para um subconjunto <i>S</i> &sube; <i>E</i>, &delta;<sup>&minus;</sup>(<i>S</i>) representa as permissões com origem fora de <i>S</i> e destino em <i>S</i>.</p>

<p>Cada permissão <i>p</i> &isin; <i>P</i> possui custo administrativo inteiro <i>c<sub>p</sub></i> &ge; 0, custo reduzido inteiro 0 &le; <i>&ccirc;<sub>p</sub></i> &lt; <i>c<sub>p</sub></i> após a instalação de sua prensa e custo de instalação inteiro <i>b<sub>p</sub></i> &ge; 0, sujeito ao orçamento global inteiro <i>B</i> &ge; 0. Define-se a economia estritamente positiva obtida ao instalar a prensa da permissão <i>p</i> como <i>s<sub>p</sub></i> = <i>c<sub>p</sub></i> &minus; <i>&ccirc;<sub>p</sub></i> &gt; 0. Uma solução viável é um par (<i>F</i>, <i>I</i>) com <i>I</i> &sube; <i>F</i> &sube; <i>P</i> tal que <i>F</i> forme uma arborescência geradora enraizada em <i>q</i> e &sum;<sub><i>p</i>&isin;<i>I</i></sub> <i>b<sub>p</sub></i> &le; <i>B</i>. Separando o custo integral das permissões selecionadas do desconto proporcionado pelas prensas instaladas, o custo total a minimizar escreve-se de forma linear:</p>

<div class="eq-row">
  <div class="eq-expr">
    custo(<i>F</i>, <i>I</i>) = <span class="sum">&sum;</span><sub><i>p</i> &isin; <i>F</i>\<i>I</i></sub> <i>c<sub>p</sub></i> + <span class="sum">&sum;</span><sub><i>p</i> &isin; <i>I</i></sub> <i>&ccirc;<sub>p</sub></i> = <span class="sum">&sum;</span><sub><i>p</i> &isin; <i>F</i></sub> <i>c<sub>p</sub></i> &minus; <span class="sum">&sum;</span><sub><i>p</i> &isin; <i>I</i></sub> <i>s<sub>p</sub></i>.
  </div>
  <div class="eq-num">(1)</div>
</div>

<h3>2.1 Modelo Compacto com Fluxo de Uma Mercadoria (F<sub>1</sub>)</h3>

<p>Para formular o IOAD como um programa linear inteiro misto compacto, introduzem-se duas famílias de variáveis binárias e uma família auxiliar contínua. A variável <i>x<sub>p</sub></i> &isin; {0, 1} vale 1 se a permissão <i>p</i> integra a arborescência <i>F</i>, e 0 caso contrário; a variável <i>y<sub>p</sub></i> &isin; {0, 1} vale 1 se a prensa de <i>p</i> é instalada (isto é, <i>p</i> &isin; <i>I</i>); por fim, a variável contínua <i>f<sub>p</sub></i> &ge; 0 indica a quantidade de fluxo artificial enviada pela permissão <i>p</i> exclusivamente para assegurar a alcançabilidade a partir da raiz <i>q</i>. A formulação compacta, denotada (<i>F</i><sub>1</sub>), é expressa pelas equações (2) a (10).</p>

<table class="math-block">
  <tr>
    <td class="m-op">min</td>
    <td class="m-eq"><span class="sum">&sum;</span><sub><i>p</i>&isin;<i>P</i></sub> <i>c<sub>p</sub> x<sub>p</sub></i> &minus; <span class="sum">&sum;</span><sub><i>p</i>&isin;<i>P</i></sub> <i>s<sub>p</sub> y<sub>p</sub></i></td>
    <td class="m-quant"></td>
    <td class="m-num">(2)</td>
  </tr>
  <tr>
    <td class="m-op">s.a.</td>
    <td class="m-eq"><span class="sum">&sum;</span><sub><i>p</i>&isin;&delta;<sup>&minus;</sup>(<i>j</i>)</sub> <i>x<sub>p</sub></i> = 1,</td>
    <td class="m-quant">&forall; <i>j</i> &isin; <i>E</i> \ {<i>q</i>},</td>
    <td class="m-num">(3)</td>
  </tr>
  <tr>
    <td class="m-op"></td>
    <td class="m-eq"><span class="sum">&sum;</span><sub><i>p</i>&isin;&delta;<sup>&minus;</sup>(<i>q</i>)</sub> <i>x<sub>p</sub></i> = 0,</td>
    <td class="m-quant"></td>
    <td class="m-num">(4)</td>
  </tr>
  <tr>
    <td class="m-op"></td>
    <td class="m-eq"><span class="sum">&sum;</span><sub><i>p</i>&isin;&delta;<sup>+</sup>(<i>q</i>)</sub> <i>f<sub>p</sub></i> = <i>n</i> &minus; 1,</td>
    <td class="m-quant"></td>
    <td class="m-num">(5)</td>
  </tr>
  <tr>
    <td class="m-op"></td>
    <td class="m-eq"><span class="sum">&sum;</span><sub><i>p</i>&isin;&delta;<sup>&minus;</sup>(<i>j</i>)</sub> <i>f<sub>p</sub></i> &minus; <span class="sum">&sum;</span><sub><i>p</i>&isin;&delta;<sup>+</sup>(<i>j</i>)</sub> <i>f<sub>p</sub></i> = 1,</td>
    <td class="m-quant">&forall; <i>j</i> &isin; <i>E</i> \ {<i>q</i>},</td>
    <td class="m-num">(6)</td>
  </tr>
  <tr>
    <td class="m-op"></td>
    <td class="m-eq"><i>f<sub>p</sub></i> &le; (<i>n</i> &minus; 1) <i>x<sub>p</sub></i>,</td>
    <td class="m-quant">&forall; <i>p</i> &isin; <i>P</i>,</td>
    <td class="m-num">(7)</td>
  </tr>
  <tr>
    <td class="m-op"></td>
    <td class="m-eq"><span class="sum">&sum;</span><sub><i>p</i>&isin;<i>P</i></sub> <i>b<sub>p</sub> y<sub>p</sub></i> &le; <i>B</i>,</td>
    <td class="m-quant"></td>
    <td class="m-num">(8)</td>
  </tr>
  <tr>
    <td class="m-op"></td>
    <td class="m-eq"><i>y<sub>p</sub></i> &le; <i>x<sub>p</sub></i>,</td>
    <td class="m-quant">&forall; <i>p</i> &isin; <i>P</i>,</td>
    <td class="m-num">(9)</td>
  </tr>
  <tr>
    <td class="m-op"></td>
    <td class="m-eq"><i>x<sub>p</sub></i>, <i>y<sub>p</sub></i> &isin; {0, 1}, &nbsp; <i>f<sub>p</sub></i> &ge; 0,</td>
    <td class="m-quant">&forall; <i>p</i> &isin; <i>P</i>.</td>
    <td class="m-num">(10)</td>
  </tr>
</table>

<p>As restrições (3) e (4) impõem que cada escritório distinto da raiz possua grau de entrada exatamente igual a 1 e que nenhum arco selecionado entre em <i>q</i>, fixando |<i>F</i>| = <i>n</i> &minus; 1. As restrições (5), (6) e (7) compõem o subsistema de fluxo de uma mercadoria: o Arquivo Imperial emite <i>n</i> &minus; 1 unidades de fluxo, cada um dos demais escritórios consome exatamente uma unidade e o fluxo só trafega em arcos com <i>x<sub>p</sub></i> = 1. Com isso, todos os <i>n</i> vértices tornam-se alcançáveis a partir de <i>q</i> usando apenas <i>n</i> &minus; 1 arcos, o que impede a formação de ciclos desconexos e garante que <i>F</i> seja uma arborescência geradora enraizada em <i>q</i>. Observa-se que, uma vez removidos os arcos que entram em <i>q</i>, a equação (5) decorre algebricamente da soma das equações (6) sobre <i>E</i> \ {<i>q</i>}, sendo mantida no modelo por clareza estrutural. A restrição (8) modela a mochila sobre o orçamento de prensas, enquanto (9) garante <i>I</i> &sube; <i>F</i>, vedando o gasto de orçamento em permissões não selecionadas.</p>

<h3>2.2 Pré-processamento Exato e Formulação Alternativa por Cortes (F<sub>2</sub>)</h3>

<p>Antes de submeter (<i>F</i><sub>1</sub>) ao solver, aplicam-se reduções exatas que preservam ao menos uma solução ótima e reduzem o número de variáveis e restrições. Permissões que entram na raiz (<i>h</i>(<i>p</i>) = <i>q</i>) e laços (<i>t</i>(<i>p</i>) = <i>h</i>(<i>p</i>)) são descartados de imediato, dispensando (4). Permissões com <i>b<sub>p</sub></i> &gt; <i>B</i> jamais podem receber prensa e têm <i>y<sub>p</sub></i> = 0 fixado; inversamente, permissões com prensa gratuita (<i>b<sub>p</sub></i> = 0) e economia <i>s<sub>p</sub></i> &gt; 0 admitem sempre solução ótima com <i>y<sub>p</sub></i> = <i>x<sub>p</sub></i>, permitindo substituir <i>y<sub>p</sub></i> diretamente na função objetivo e eliminar essa variável binária. Ademais, entre duas permissões paralelas <i>p</i> e <i>p</i>&prime; com mesma origem e mesmo destino, se <i>c<sub>p</sub></i> &le; <i>c<sub>p&prime;</sub></i>, <i>&ccirc;<sub>p</sub></i> &le; <i>&ccirc;<sub>p&prime;</sub></i> e <i>b<sub>p</sub></i> &le; <i>b<sub>p&prime;</sub></i>, então <i>p</i>&prime; é dominada e removida. Finalmente, aperta-se o coeficiente de capacidade em (7) para <i>f<sub>p</sub></i> &le; (<i>n</i> &minus; 2)<i>x<sub>p</sub></i> sempre que <i>p</i> &notin; &delta;<sup>+</sup>(<i>q</i>), visto que apenas arcos que saem diretamente da raiz podem transportar todas as <i>n</i> &minus; 1 unidades de fluxo.</p>

<p>Uma formulação alternativa mais forte, denotada (<i>F</i><sub>2</sub>), substitui o subsistema de fluxo (5)–(7) pela família exponencial de cortes dirigidos &sum;<sub><i>p</i>&isin;&delta;<sup>&minus;</sup>(<i>S</i>)</sub> <i>x<sub>p</sub></i> &ge; 1 para todo &empty; &ne; <i>S</i> &sube; <i>E</i> \ {<i>q</i>}. Embora exija separação dinâmica por problemas de fluxo máximo/corte mínimo em um esquema de <i>branch-and-cut</i>, sua relaxação linear domina estritamente a de (<i>F</i><sub>1</sub>): somando os balanços (6) sobre <i>S</i> obtém-se apenas &sum;<sub><i>p</i>&isin;&delta;<sup>&minus;</sup>(<i>S</i>)</sub> <i>x<sub>p</sub></i> &ge; |<i>S</i>|/(<i>n</i> &minus; 1), que pode ser substancialmente menor que 1, ao passo que toda solução fracionária que respeita os cortes de (<i>F</i><sub>2</sub>) estende-se a um fluxo viável em (<i>F</i><sub>1</sub>) pelo teorema do fluxo máximo e corte mínimo. A estritude verifica-se já para <i>n</i> &gt; 3, quando dois vértices <i>u</i> e <i>v</i> recebem fração 1/(<i>n</i> &minus; 1) de <i>q</i> e 1 &minus; 1/(<i>n</i> &minus; 1) um do outro, satisfazendo (<i>F</i><sub>1</sub>) mas violando o corte de <i>S</i> = {<i>u</i>, <i>v</i>}. Neste trabalho, adota-se (<i>F</i><sub>1</sub>) como modelo MILP de referência — por possuir 2<i>m</i> variáveis binárias, <i>m</i> variáveis contínuas e aproximadamente 2<i>n</i> + 2<i>m</i> restrições — e emprega-se um separador exato de cortes sobre (<i>F</i><sub>2</sub>) para quantificar empiricamente o ganho na relaxação linear nas instâncias menores.</p>

<h2>3. Descrição da Solução: Meta-heurística Simulated Annealing</h2>

<p>A meta-heurística desenvolvida baseia-se em <i>Simulated Annealing</i> (Metropolis et al., 1953; Kirkpatrick et al., 1983), projetada de modo a explorar exclusivamente soluções viáveis e concentrar o esforço computacional na estrutura combinatória da arborescência, delegando a decisão das prensas a um decodificador incremental ultra-rápido combinado com avaliação exata seletiva.</p>

<h3>3.1 Representação, Decodificador Guloso e Avaliação Incremental em O(log m)</h3>

<p>Uma solução candidata é representada unicamente por um vetor de pais &pi; de tamanho <i>n</i>, em que &pi;(<i>j</i>) &isin; &delta;<sup>&minus;</sup>(<i>j</i>) armazena o identificador da permissão de entrada escolhida para cada escritório <i>j</i> &ne; <i>q</i>. Todo vetor &pi; acíclico corresponde bijetivamente a uma arborescência geradora válida enraizada em <i>q</i>. O conjunto de prensas <i>I</i> não faz parte da codificação: fixada a arborescência &pi;, escolher <i>I</i> &sube; <i>F</i>(&pi;) equivale a resolver uma instância da mochila 0-1 com <i>n</i> &minus; 1 itens, lucros <i>s<sub>p</sub></i> = <i>c<sub>p</sub></i> &minus; <i>&ccirc;<sub>p</sub></i>, pesos <i>b<sub>p</sub></i> e capacidade <i>B</i>. Essa decomposição reduz drasticamente o espaço de busca e elimina a necessidade de termos de penalidade para inviabilidade.</p>

<p>Como resolver a mochila exatamente por programação dinâmica em cada iteração do <i>Simulated Annealing</i> limitaria o número de saltos avaliados por segundo, a busca é guiada pela função objetivo aproximada <i>f&#771;</i>(&pi;) = &sum;<sub><i>j</i>&ne;<i>q</i></sub> <i>c</i><sub>&pi;(<i>j</i>)</sub> &minus; <i>S</i><sub>gul</sub>(&pi;), em que <i>S</i><sub>gul</sub>(&pi;) é a economia retornada por um decodificador guloso de prefixo. Nesse decodificador, todas as prensas gratuitas (<i>b<sub>p</sub></i> = 0) são instaladas automaticamente, aquelas com <i>b<sub>p</sub></i> &gt; <i>B</i> são ignoradas e as demais permissões ativas são consideradas em ordem decrescente exata da razão <i>s<sub>p</sub></i>/<i>b<sub>p</sub></i> (comparada via multiplicação cruzada em aritmética inteira de 128 bits para evitar imprecisão de ponto flutuante), selecionando-se o maior prefixo contínuo que cabe no orçamento <i>B</i> e interrompendo no primeiro item que excede a capacidade restante (o item de quebra). Pela estrutura da relaxação linear da mochila, o erro absoluto dessa aproximação em relação ao ótimo exato da arborescência é rigorosamente limitado por 0 &le; <i>f&#771;</i>(&pi;) &minus; <i>f</i><sup>*</sup>(&pi;) &le; max<sub><i>p</i></sub> <i>s<sub>p</sub></i>.</p>

<p>A escolha específica pelo guloso de prefixo — em vez da variante que salta o item de quebra — viabiliza uma aceleração estrutural decisiva. Todas as <i>m</i> permissões viáveis da instância são ordenadas uma única vez no pré-processamento segundo <i>s<sub>p</sub></i>/<i>b<sub>p</sub></i>, recebendo postos globais fixos de 1 a <i>K</i> &le; <i>m</i>. Mantêm-se então duas árvores de Fenwick, ou <i>Binary Indexed Trees</i> (Fenwick, 1994), indexadas por esses postos globais e povoadas apenas pelas permissões atualmente ativas em &pi;: uma árvore acumula os custos de instalação <i>b<sub>p</sub></i> e a outra acumula as economias <i>s<sub>p</sub></i>. Cada troca de arco na arborescência desativa uma permissão antiga e ativa uma nova por meio de duas atualizações pontuais em <i>O</i>(log <i>m</i>), após o que a localização do maior prefixo de custo até <i>B</i> e a leitura simultânea da economia acumulada <i>S</i><sub>gul</sub>(&pi;) realizam-se em uma única descida binária (<i>binary lifting</i>) de complexidade <i>O</i>(log <i>m</i>), sem jamais reordenar ou percorrer os <i>n</i> &minus; 1 arcos da solução.</p>

<h3>3.2 Arquivo Elite, Programação Dinâmica Exata e Discrepância de Ordenação</h3>

<p>Como <i>f&#771;</i>(&pi;) é uma aproximação de <i>f</i><sup>*</sup>(&pi;), duas arborescências distintas podem ter sua ordem relativa invertida entre o decodificador guloso e o custo exato. Para impedir que soluções verdadeiramente superiores sejam descartadas durante a busca, mantém-se um arquivo elite de capacidade <i>E</i> = 20 contendo as melhores arborescências distintas segundo <i>f&#771;</i>, com deduplicação rápida via <i>hash</i> FNV-1a de 64 bits e conferência exata do vetor &pi;. Ao final de cada nível de temperatura, todas as entradas do arquivo elite ainda não avaliadas têm sua mochila resolvida exatamente por programação dinâmica em tempo <i>O</i>((<i>n</i> &minus; 1)<i>B</i>) e memória <i>O</i>(<i>B</i>), utilizando um único vetor reaproveitado de capacidades percorrido em ordem decrescente e com atalho imediato quando a soma dos pesos ativos já cabe em <i>B</i>. A solução incumbente oficial é atualizada exclusivamente pelo menor custo exato encontrado. Apenas ao término da execução realiza-se uma única reconstrução explícita do conjunto ótimo de prensas <i>I</i><sup>*</sup> por meio de uma matriz compacta de bits (<i>bitset</i>), garantindo memória reduzida mesmo para <i>n</i> = 500 e <i>B</i> elevado.</p>

<h3>3.3 Solução Inicial, Vizinhança Simétrica e Esquema de Resfriamento</h3>

<p>Antes da construção inicial, uma busca em largura (BFS) a partir da raiz <i>q</i> verifica em tempo <i>O</i>(<i>n</i> + <i>m</i>) se todos os escritórios são alcançáveis, encerrando prontamente com diagnóstico de inviabilidade caso contrário. Em seguida, calcula-se a arborescência geradora mínima sobre os custos originais <i>c<sub>p</sub></i> pelo algoritmo de Chu–Liu/Edmonds adaptado a multidígrafos com contração iterativa de ciclos. Para diversificar as réplicas independentes, as execuções subsequentes perturbam multiplicativamente os custos como <i>c</i>&prime;<sub><i>p</i></sub> = &lceil;<i>c<sub>p</sub></i>(1 + &epsilon;<sub><i>p</i></sub>)&rceil;, com &epsilon;<sub><i>p</i></sub> ~ <i>U</i>[&minus;&delta;, &delta;] e &delta; = 0,20, preservando a positividade dos custos e a existência garantida de arborescência geradora.</p>

<p>A vizinhança adotada é a <i>troca de pai</i>: seleciona-se uniformemente um escritório <i>j</i> &ne; <i>q</i> entre os <i>n</i> &minus; 1 possíveis e, em seguida, uniformemente uma permissão candidata <i>p</i>&prime; &isin; &delta;<sup>&minus;</sup>(<i>j</i>) dentre todos os arcos que entram em <i>j</i>, incluindo o arco atualmente utilizado &pi;(<i>j</i>). Caso <i>p</i>&prime; = &pi;(<i>j</i>) ou a substituição introduza um ciclo — verificado em tempo proporcional à profundidade do vértice subindo de <i>t</i>(<i>p</i>&prime;) até encontrar <i>j</i> ou <i>q</i> — a iteração é contabilizada como salto sem movimento, sem renormalização sobre o subconjunto de movimentos válidos. Essa regra garante que a probabilidade de propor qualquer transição válida e a de propor sua inversa sejam ambas iguais a 1 / ((<i>n</i> &minus; 1)|&delta;<sup>&minus;</sup>(<i>j</i>)|), tornando a distribuição de proposta exatamente simétrica e permitindo aplicar o critério de Metropolis sem fator corretivo de Hastings.</p>

<p>O algoritmo segue o esquema clássico de dois laços encadeados, realizando <i>I</i> = &kappa;(<i>n</i> &minus; 1) saltos em cada nível de temperatura (com &kappa; = 50) e aplicando resfriamento geométrico <i>T</i> &larr; <i>rT</i> (com <i>r</i> = 0,98). A temperatura inicial <i>T</i><sub>0</sub> é calibrada automaticamente para cada instância mirando uma probabilidade de aceitação inicial de movimentos de piora <i>p<sub>i</sub></i> = 0,90: a partir de uma amostra inicial de 1.000 saltos obtém-se a estimativa <i>T</i> = &minus;&Delta;&#772;<sup>+</sup> / ln(<i>p<sub>i</sub></i>), refinada em até 20 sondagens curtas por duplicação/divisão e bisseção até enquadrar a taxa observada em <i>p<sub>i</sub></i> &plusmn; 0,02. O critério de congelamento monitora a taxa de aceitação por nível: caso não haja melhoria no nível e a taxa fique abaixo de <i>p<sub>f</sub></i> = 0,02, incrementa-se um contador de congelamento (zerado sempre que uma nova melhor solução surge). Na versão de referência (<code>SA_ref</code>), a execução encerra ao atingir cinco níveis congelados ou o tempo limite; na variante com reaquecimento (<code>SA_reheat</code>), ao congelar o algoritmo retorna à melhor arborescência exata incumbente e eleva a temperatura para 0,5 <i>T</i><sub>0</sub>, repetindo esse procedimento no máximo cinco vezes. O Algoritmo 1 sintetiza o fluxo completo.</p>

<div class="algo-box">
  <div class="algo-title">Algoritmo 1: Simulated Annealing com Fenwick e Arquivo Elite para o IOAD</div>
  <div class="algo-line"><span class="algo-ln">1:</span><span class="algo-code"><span class="kw">se</span> não existir caminho de <i>q</i> a todos os vértices (BFS) <span class="kw">então retorne</span> INVIÁVEL</span></div>
  <div class="algo-line"><span class="algo-ln">2:</span><span class="algo-code">&pi; &larr; ChuLiuEdmonds(<i>c</i> ou <i>c</i>&prime; perturbado); inicialize as duas árvores de Fenwick com &pi;</span></div>
  <div class="algo-line"><span class="algo-ln">3:</span><span class="algo-code"><i>f</i><sub>atual</sub> &larr; <i>f&#771;</i>(&pi;); &nbsp; <i>A</i> &larr; ArquivoElite(<i>E</i> = 20); &nbsp; insira (&pi;, <i>f</i><sub>atual</sub>) em <i>A</i> e avalie por DP exata &rarr; &pi;<sup>*</sup>, <i>f</i><sup>*</sup></span></div>
  <div class="algo-line"><span class="algo-ln">4:</span><span class="algo-code"><i>T</i><sub>0</sub> &larr; CalibrarTemperaturaInicial(&pi;, <i>p<sub>i</sub></i> = 0,90); &nbsp; <i>T</i> &larr; <i>T</i><sub>0</sub>; &nbsp; <i>cong</i> &larr; 0; &nbsp; <i>reaq</i> &larr; 0</span></div>
  <div class="algo-line"><span class="algo-ln">5:</span><span class="algo-code"><span class="kw">enquanto</span> tempo decorrido &lt; <i>t</i><sub>max</sub> <span class="kw">faça</span></span></div>
  <div class="algo-line"><span class="algo-ln">6:</span><span class="algo-code">&emsp;<i>aceitos</i> &larr; 0; &nbsp; <i>melhorou</i> &larr; falso</span></div>
  <div class="algo-line"><span class="algo-ln">7:</span><span class="algo-code">&emsp;<span class="kw">para</span> <i>it</i> &larr; 1 <span class="kw">até</span> &kappa;(<i>n</i> &minus; 1) <span class="kw">faça</span></span></div>
  <div class="algo-line"><span class="algo-ln">8:</span><span class="algo-code">&emsp;&emsp;sorteie <i>j</i> &isin; <i>E</i> \ {<i>q</i>} e <i>p</i>&prime; &isin; &delta;<sup>&minus;</sup>(<i>j</i>) uniformemente</span></div>
  <div class="algo-line"><span class="algo-ln">9:</span><span class="algo-code">&emsp;&emsp;<span class="kw">se</span> <i>p</i>&prime; = &pi;(<i>j</i>) <span class="kw">ou</span> trocar &pi;(<i>j</i>) por <i>p</i>&prime; cria ciclo <span class="kw">então continue</span></span></div>
  <div class="algo-line"><span class="algo-ln">10:</span><span class="algo-code">&emsp;&emsp;atualize Fenwick(desativa &pi;(<i>j</i>), ativa <i>p</i>&prime;) em <i>O</i>(log <i>m</i>); &nbsp; <i>f</i><sub>novo</sub> &larr; <i>f&#771;</i>; &nbsp; &Delta; &larr; <i>f</i><sub>novo</sub> &minus; <i>f</i><sub>atual</sub></span></div>
  <div class="algo-line"><span class="algo-ln">11:</span><span class="algo-code">&emsp;&emsp;<span class="kw">se</span> &Delta; &le; 0 <span class="kw">ou</span> <i>U</i>(0, 1) &lt; exp(&minus;&Delta; / <i>T</i>) <span class="kw">então</span></span></div>
  <div class="algo-line"><span class="algo-ln">12:</span><span class="algo-code">&emsp;&emsp;&emsp;&pi;(<i>j</i>) &larr; <i>p</i>&prime;; &nbsp; <i>f</i><sub>atual</sub> &larr; <i>f</i><sub>novo</sub>; &nbsp; <i>aceitos</i> &larr; <i>aceitos</i> + 1; &nbsp; tente inserir (&pi;, <i>f</i><sub>atual</sub>) em <i>A</i></span></div>
  <div class="algo-line"><span class="algo-ln">13:</span><span class="algo-code">&emsp;&emsp;&emsp;<span class="kw">se</span> <i>f</i><sub>atual</sub> melhora melhor <i>f&#771;</i> global <span class="kw">então</span> <i>melhorou</i> &larr; verdadeiro</span></div>
  <div class="algo-line"><span class="algo-ln">14:</span><span class="algo-code">&emsp;&emsp;<span class="kw">senão</span> reverta atualização nas árvores de Fenwick</span></div>
  <div class="algo-line"><span class="algo-ln">15:</span><span class="algo-code">&emsp;avalie entradas pendentes de <i>A</i> via DP exata; atualize &pi;<sup>*</sup>, <i>f</i><sup>*</sup> e <i>melhorou</i> se houve ganho</span></div>
  <div class="algo-line"><span class="algo-ln">16:</span><span class="algo-code">&emsp;<span class="kw">se</span> <i>melhorou</i> <span class="kw">então</span> <i>cong</i> &larr; 0 &nbsp; <span class="kw">senão se</span> <i>aceitos</i> / (&kappa;(<i>n</i> &minus; 1)) &lt; <i>p<sub>f</sub></i> <span class="kw">então</span> <i>cong</i> &larr; <i>cong</i> + 1</span></div>
  <div class="algo-line"><span class="algo-ln">17:</span><span class="algo-code">&emsp;<i>T</i> &larr; <i>r</i> &middot; <i>T</i></span></div>
  <div class="algo-line"><span class="algo-ln">18:</span><span class="algo-code">&emsp;<span class="kw">se</span> <i>cong</i> &ge; 5 <span class="kw">então</span></span></div>
  <div class="algo-line"><span class="algo-ln">19:</span><span class="algo-code">&emsp;&emsp;<span class="kw">se</span> reaquecimento ativo <span class="kw">e</span> <i>reaq</i> &lt; 5 <span class="kw">então</span> <i>reaq</i> &larr; <i>reaq</i> + 1; &pi; &larr; &pi;<sup>*</sup>; reinicie Fenwick; <i>T</i> &larr; 0,5 <i>T</i><sub>0</sub>; <i>cong</i> &larr; 0</span></div>
  <div class="algo-line"><span class="algo-ln">20:</span><span class="algo-code">&emsp;&emsp;<span class="kw">senão interrompa</span></span></div>
  <div class="algo-line"><span class="algo-ln">21:</span><span class="algo-code">reconstrua conjunto ótimo de prensas <i>I</i><sup>*</sup> para &pi;<sup>*</sup> via DP com <i>bitset</i> e <span class="kw">retorne</span> (<i>F</i>(&pi;<sup>*</sup>), <i>I</i><sup>*</sup>, <i>f</i><sup>*</sup>)</span></div>
</div>

<h3>3.4 Implementação, Modularidade e Verificação Independente</h3>

<p>A meta-heurística foi implementada integralmente em C++17 padrão, sem qualquer dependência de bibliotecas externas ou proprietárias, organizada em módulos de cabeçalho isolados: entrada e saída (<code>src/ioad_io.hpp</code>), alcançabilidade e algoritmo de Chu–Liu/Edmonds para multidígrafos (<code>src/edmonds.hpp</code>), avaliador incremental por duas árvores de Fenwick e programação dinâmica exata com reconstrução por <i>bitset</i> (<code>src/knapsack.hpp</code>), e o núcleo do <i>Simulated Annealing</i> (<code>src/sa_ioad.cpp</code>). Todos os parâmetros são configuráveis por linha de comando com gerador pseudoaleatório determinístico (<code>std::mt19937_64</code>), garantindo reprodutibilidade exata por semente. O modelo matemático (<i>F</i><sub>1</sub>) e o separador de cortes da relaxação de (<i>F</i><sub>2</sub>) foram implementados em Python (<code>scripts/solve_milp.py</code>) utilizando a interface aberta <code>scipy.optimize.milp</code> sobre o solver livre HiGHS (Huangfu e Hall, 2018). Adicionalmente, desenvolveu-se um verificador independente em C++17 (<code>src/verifier.cpp</code>) que reconstrói o grafo a partir do arquivo de instância e checa, para cada solução produzida tanto pelo MILP quanto pelo SA, a validade dos identificadores, a propriedade de arborescência geradora enraizada em <i>q</i>, a inclusão <i>I</i> &sube; <i>F</i>, o respeito ao orçamento <i>B</i> e a igualdade exata do custo reportado.</p>

<h2>4. Resultados Obtidos e Análise</h2>

<p>Todos os experimentos foram conduzidos em um computador equipado com processador Intel Core i5-10400F (6 núcleos físicos e 12 lógicos, 2,90 GHz) e 15,9 GB de memória RAM, executando Windows 11 Pro (64 bits). A meta-heurística e o verificador foram compilados com software livre <code>g++ 16.2.0</code> (MinGW-W64) com as opções <code>-std=c++17 -O2</code>, enquanto o modelo matemático foi executado em Python 3.14.3 com SciPy 1.18.1 e solver HiGHS. Antes dos experimentos de desempenho, uma suíte de testes unitários (<code>tests/test_components.cpp</code>) validou rigorosamente cada componente crítico: o algoritmo de Chu–Liu/Edmonds foi contrastado contra enumeração exaustiva em 15 multidígrafos com ciclos aninhados e arcos paralelos; o avaliador por árvores de Fenwick produziu resultados idênticos bit a bit ao guloso de prefixo referência ao longo de 15.216 trocas de arco consecutivas; e a programação dinâmica exata com reconstrução foi confirmada contra busca exaustiva 2<sup><i>n</i>&minus;1</sup> e sobre instâncias de grande porte.</p>

<p>O conjunto experimental é composto por sete instâncias sintéticas geradas com estrutura fiel às dimensões especificadas para o IOAD, variando de <i>n</i> = 15 (<i>m</i> = 84) até <i>n</i> = 500 (<i>m</i> = 5.988 permissões e orçamento <i>B</i> = 42.253), cobrindo desde instâncias pequenas com otimalidade provada imediata até a escala máxima do problema. Para cada instância, executaram-se três réplicas independentes (sementes 1000, 1017 e 1034, com réplica 0 partindo de Chu–Liu/Edmonds puro e réplicas 1 e 2 com perturbação &delta; = 0,20) tanto para <code>SA_ref</code> quanto para <code>SA_reheat</code>, com parâmetros <i>r</i> = 0,98, &kappa; = 50, <i>p<sub>i</sub></i> = 0,90, <i>p<sub>f</sub></i> = 0,02 e <i>E</i> = 20. O limite de tempo foi de 30 s para o SA — sob o qual todas as sete instâncias completaram naturalmente o resfriamento — e de 15 s para o solver MILP (<i>F</i><sub>1</sub>), registrando-se adicionalmente uma bateria preliminar de 8 s para observar o impacto do truncamento prematuro em <i>n</i> = 500. Cem por cento das soluções geradas (MILP e SA) foram aprovadas sem exceção pelo verificador independente.</p>

<h3>4.1 Desempenho Geral: Meta-heurística versus Modelo Matemático</h3>

<p>A Tabela 1 sintetiza os resultados computacionais exigidos para cada instância. Como o IOAD é um problema de minimização, a melhoria percentual da melhor solução da heurística (<i>SF</i>) em relação à solução inicial (<i>SI</i>) é calculada por 100 &times; (<i>SI</i> &minus; <i>SF</i>)/<i>SI</i>, de modo que valores positivos indicam redução de custo, enquanto o desvio percentual em relação ao melhor valor conhecido (<i>BKV</i>) é dado por 100 &times; (<i>SF</i> &minus; <i>BKV</i>)/<i>BKV</i>, sendo 0% o alcance exato do melhor valor conhecido.</p>

<div class="table-wrap">
  <div class="table-caption"><b>Tabela 1:</b> Resultados computacionais consolidados — Meta-heurística Simulated Annealing (limite 30 s) e Solver MILP (<i>F</i><sub>1</sub>, HiGHS, limite 15 s).</div>
  <table class="academic">
    <thead>
      <tr class="group-hdr">
        <th class="left" colspan="3">Instância</th>
        <th class="center" colspan="6">Meta-heurística Simulated Annealing</th>
        <th class="center" colspan="4">Solver MILP (F<sub>1</sub> / HiGHS)</th>
      </tr>
      <tr>
        <th class="left">Nome</th>
        <th><i>n</i></th>
        <th><i>m</i></th>
        <th>SI</th>
        <th>SF</th>
        <th>BKV</th>
        <th>Melh. (%)</th>
        <th>Desv. (%)</th>
        <th><i>t</i><sub>SA</sub> (s)</th>
        <th>Sol.</th>
        <th>Limite</th>
        <th>Gap (%)</th>
        <th><i>t</i><sub>MILP</sub> (s)</th>
      </tr>
    </thead>
    <tbody>
      __T1_ROWS__
    </tbody>
  </table>
  <div class="table-note">Notas: SI corresponde ao custo exato da arborescência inicial de Chu–Liu/Edmonds; SF ao menor custo exato obtido pelo SA; BKV ao menor valor conhecido entre todos os métodos; <i>t</i><sub>SA</sub> ao tempo médio de execução da variante que atingiu SF. Fórmulas de minimização: Melh. = 100&middot;(SI &minus; SF)/SI; Desv. = 100&middot;(SF &minus; BKV)/BKV.</div>
</div>

<p>Os números da Tabela 1 evidenciam que o <i>Simulated Annealing</i> proporciona ganhos expressivos e consistentes sobre a construção inicial polinomial. Em média, a meta-heurística reduziu o custo inicial em 13,32%, alcançando reduções entre 12,60% e 15,86% em todas as instâncias a partir de <i>n</i> = 25. Nas três instâncias menores (<i>n</i> = 15, 25 e 40), o SA atingiu exatamente o ótimo global provado (desvio de 0,000%) em menos de um décimo de segundo. Nas instâncias médias e grandes (<i>n</i> = 100, 200, 300 e 500), mesmo lidando com até 5.988 permissões, o melhor custo exato permaneceu notavelmente próximo ao melhor valor conhecido, com desvios de apenas 0,029% em <i>n</i> = 100, 0,402% em <i>n</i> = 200, 0,403% em <i>n</i> = 300 e 0,390% em <i>n</i> = 500, totalizando um desvio médio global de apenas 0,175%.</p>

<p>O contraste entre o orçamento preliminar de 8 s e o limite de 30 s na maior instância (<code>synth_large_500</code>) ilustra com clareza a dinâmica de convergência do resfriamento geométrico. Sob o limite truncado de 8 s, a busca em <i>n</i> = 500 era interrompida ainda em regime quente (temperatura final em torno de 18, antes de atingir qualquer nível congelado), estacionando em custo 60.344 (3,761% acima do BKV). Ao conceder 30 s, a versão de referência congelou naturalmente entre 10,98 s e 13,34 s — portanto sem sequer consumir metade do orçamento temporal — derrubando o custo para 58.384 e reduzindo o desvio em quase uma ordem de grandeza, para 0,390%. A Figura 1 exibe visualmente essa compressão do erro entre o ponto de partida de Chu–Liu/Edmonds e o resultado final da meta-heurística em toda a faixa de dimensões testada.</p>

<div class="fig-wrap">
  <img src="__U1__" alt="Qualidade do Simulated Annealing vs. Chute Inicial">
  <div class="fig-caption"><b>Figura 1:</b> Desvio percentual acima do BKV da solução inicial de Chu–Liu/Edmonds (barras cinzas) e da melhor solução exata obtida pelo Simulated Annealing sob limite de 30 s (barras verdes).</div>
</div>

<p>Quanto ao solver exato HiGHS sobre o modelo compacto (<i>F</i><sub>1</sub>), observa-se excelente desempenho nas instâncias sintéticas após o pré-processamento exato (que removeu, por exemplo, 305 arcos dominados e eliminou 175 variáveis binárias gratuitas em <i>n</i> = 500). O solver provou otimalidade absoluta (ou dentro da tolerância padrão de 0,01%) até <i>n</i> = 300 em 0,15 s a 6,05 s, mas atingiu o limite de 15 s na instância de 500 escritórios sem encerrar a árvore de busca (<i>gap</i> residual de 0,010%). Destaca-se que o SA mostrou-se sistematicamente mais rápido do que o MILP até <i>n</i> = 300 e atingiu qualidade inferior a 0,40% do BKV em tempo inferior ao do solver também em <i>n</i> = 500 (12,14 s contra 15,08 s).</p>

<h3>4.2 Análise do Arquivo Elite, Discrepância de Ordenação e Reaquecimento</h3>

<p>A Tabela 2 detalha a comparação isolada entre a versão de referência (<code>SA_ref</code>) e a variante com reaquecimento (<code>SA_reheat</code>), reportando melhor valor, média, desvio-padrão, tempos médios até a melhor solução e total, bem como as métricas de discrepância entre a função guia aproximada <i>f&#771;</i> e o custo exato no arquivo elite final: o coeficiente de correlação de postos &tau; de Kendall e a fração de réplicas em que a melhor arborescência exata não ocupava a primeira posição segundo <i>f&#771;</i>.</p>

<div class="table-wrap">
  <div class="table-caption"><b>Tabela 2:</b> Comparação entre <code>SA_ref</code> e <code>SA_reheat</code> (3 réplicas, limite 30 s) e métricas de discrepância no arquivo elite (<i>E</i> = 20).</div>
  <table class="academic">
    <thead>
      <tr class="group-hdr">
        <th class="left">Instância</th>
        <th class="center" colspan="3">SA Referência (sem reaquecimento)</th>
        <th class="center" colspan="3">SA Reaquecimento (até 5 reinícios)</th>
        <th class="center" colspan="2">Arquivo Elite</th>
      </tr>
      <tr>
        <th class="left">Nome</th>
        <th>Melhor</th>
        <th>Média &plusmn; DP</th>
        <th><i>t</i><sub>melh</sub> / <i>t</i><sub>tot</sub> (s)</th>
        <th>Melhor</th>
        <th>Média &plusmn; DP</th>
        <th><i>t</i><sub>melh</sub> / <i>t</i><sub>tot</sub> (s)</th>
        <th>&tau; Kendall</th>
        <th>Disc. Topo</th>
      </tr>
    </thead>
    <tbody>
      __T2_ROWS__
    </tbody>
  </table>
  <div class="table-note">Notas: <i>t</i><sub>melh</sub> e <i>t</i><sub>tot</sub> denotam, respectivamente, o tempo médio até encontrar a solução incumbente e o tempo médio total de execução. "Disc. Topo" conta em quantas das 3 réplicas a melhor solução exata do arquivo elite não era a 1ª colocada segundo a avaliação gulosa <i>f&#771;</i>.</div>
</div>

<p>Os resultados da coluna de discrepância fornecem comprovação empírica direta da principal hipótese arquitetural da meta-heurística. Embora a correlação de postos &tau; de Kendall entre <i>f&#771;</i> e o custo exato seja moderadamente alta (variando de 0,659 a 0,942), confirmando que o decodificador guloso de prefixo constitui um excelente guia rápido para a trajetória do <i>Simulated Annealing</i>, ele não preserva perfeitamente a ordenação no topo do arquivo. Nas instâncias de 100, 300 e 500 escritórios, em 2 de cada 3 réplicas a arborescência de menor custo exato não era a primeira colocada segundo <i>f&#771;</i> — chegando a ocupar a 7ª posição no ranking aproximado em execuções de <i>n</i> = 500. Conforme ilustra a Figura 2, confiar exclusivamente na melhor solução aproximada sem manter o arquivo elite avaliado por programação dinâmica resultaria em perda recorrente de soluções estritamente superiores.</p>

<div class="fig-wrap">
  <img src="__U2__" alt="Correlação de Kendall e Discrepância no Arquivo Elite">
  <div class="fig-caption"><b>Figura 2:</b> Correlação &tau; de Kendall média entre o ranking guloso <i>f&#771;</i> e o custo exato no arquivo elite, destacando em coral as instâncias em que 2 de 3 réplicas apresentaram inversão na primeira posição.</div>
</div>

<p>A comparação entre <code>SA_ref</code> e <code>SA_reheat</code>, ilustrada na Figura 3, revela um padrão nítido sobre o papel do reaquecimento. Nas instâncias pequenas (<i>n</i> = 15 e <i>n</i> = 25), ambas as variantes atingem o ótimo global com variância nula. Nas instâncias intermediárias e grandes de <i>n</i> = 40 a <i>n</i> = 300, a introdução dos reinícios a 0,5 <i>T</i><sub>0</sub> reduziu consistentemente tanto a média quanto o desvio-padrão entre réplicas: em <i>n</i> = 100 o desvio-padrão caiu de 33,2 para 14,7; em <i>n</i> = 200 caiu de 44,2 para 22,6; e em <i>n</i> = 300 a queda chegou a 80% (de 111,4 para 22,5), acompanhada ainda de melhoria no melhor custo encontrado (de 37.164 para 37.141), ao custo de aproximadamente dobrar o tempo total (de 4,29 s para 7,30 s). Já em <i>n</i> = 500, mesmo completando todos os cinco reaquecimentos em cerca de 18,3 s, a variante com reaquecimento empatou com a versão de referência (média de 58.582,3 &plusmn; 176,0), indicando que reiniciar a 0,5 <i>T</i><sub>0</sub> em instâncias dessa escala conduz a bacias locais semelhantes às já exploradas no primeiro resfriamento e que, para <i>n</i> = 500, múltiplas partidas independentes com perturbação inicial podem oferecer maior diversidade do que reaquecimentos sucessivos a partir da mesma incumbente.</p>

<div class="fig-wrap">
  <img src="__U3__" alt="Efeito do Reaquecimento na Média e Desvio-Padrão">
  <div class="fig-caption"><b>Figura 3:</b> Comparação do desvio médio em relação ao BKV (com barras de erro de &plusmn;1 desvio-padrão) entre <code>SA_ref</code> e <code>SA_reheat</code> para <i>n</i> &ge; 40 sob limite de 30 s. Em <i>n</i> = 15 e 25, ambas as variantes alcançaram 0,00% &plusmn; 0,00%.</div>
</div>

<h3>4.3 Validação Empírica da Dominância Linear de (F<sub>2</sub>) sobre (F<sub>1</sub>)</h3>

<p>Para verificar numericamente o resultado teórico apresentado na Seção 2.2, executou-se o procedimento de planos de corte sobre a relaxação linear da formulação por cortes dirigidos (<i>F</i><sub>2</sub>) nas três instâncias pequenas (<i>n</i> &le; 40), separando desigualdades violadas via fluxo máximo/corte mínimo até a convergência exata da relaxação. A Tabela 3 apresenta os limitantes inferiores obtidos por ambas as formulações e a fração do <i>gap</i> de integralidade de (<i>F</i><sub>1</sub>) fechada pela adição dos cortes.</p>

<div class="table-wrap">
  <div class="table-caption"><b>Tabela 3:</b> Comparação entre os limitantes das relaxações lineares de (<i>F</i><sub>1</sub>) e (<i>F</i><sub>2</sub>) nas instâncias com <i>n</i> &le; 40.</div>
  <table class="academic">
    <thead>
      <tr>
        <th class="left">Instância</th>
        <th><i>n</i></th>
        <th><i>m</i></th>
        <th><i>B</i></th>
        <th><i>z</i><sub>LP</sub>(<i>F</i><sub>1</sub>)</th>
        <th><i>z</i><sub>LP</sub>(<i>F</i><sub>2</sub>)</th>
        <th>Ótimo Inteiro</th>
        <th>Cortes (<i>F</i><sub>2</sub>)</th>
        <th>Gap Fechado (%)</th>
      </tr>
    </thead>
    <tbody>
      __T3_ROWS__
    </tbody>
  </table>
  <div class="table-note">Nota: "Gap Fechado" mede a redução percentual da folga de integralidade de (<i>F</i><sub>1</sub>), dada por 100&middot;(<i>z</i><sub>LP</sub>(<i>F</i><sub>2</sub>) &minus; <i>z</i><sub>LP</sub>(<i>F</i><sub>1</sub>)) / (<i>z</i><sup>*</sup> &minus; <i>z</i><sub>LP</sub>(<i>F</i><sub>1</sub>)).</div>
</div>

<p>Os resultados confirmam integralmente a dominância estrita prevista pela teoria. Em todas as instâncias avaliadas, <i>z</i><sub>LP</sub>(<i>F</i><sub>2</sub>) superou estritamente <i>z</i><sub>LP</sub>(<i>F</i><sub>1</sub>) com a adição de um número reduzido de cortes dirigidos. O efeito é particularmente expressivo em <code>synth_small_25</code>, onde apenas 21 cortes elevaram o limitante inferior de 3.672,25 para 3.771,38, fechando 77,0% do <i>gap</i> de integralidade da formulação de fluxo; de forma semelhante, em <code>synth_small_40</code> apenas 15 cortes fecharam 72,4% da folga inicial.</p>

<h2>5. Conclusão</h2>

<p>Este trabalho desenvolveu, validou e analisou soluções exatas e heurísticas para o problema do Escritório Imperial de Documentos Autênticos (IOAD). A formulação compacta de programação linear inteira mista (<i>F</i><sub>1</sub>), fortalecida por reduções exatas de pré-processamento, mostrou-se uma referência sólida para o solver livre HiGHS, ao passo que a comparação experimental com a formulação por cortes dirigidos (<i>F</i><sub>2</sub>) comprovou numericamente o fechamento de até 77% da folga linear mediante poucos cortes separados dinamicamente.</p>

<p>Na vertente heurística, a arquitetura de <i>Simulated Annealing</i> em C++17 sem dependências proprietárias atingiu os objetivos de eficiência, escalabilidade e qualidade de solução. A decomposição da representação em arborescência geradora e mochila 0-1 manteve a busca restrita ao espaço viável; o decodificador guloso de prefixo acelerado por duas árvores de Fenwick permitiu avaliar milhões de trocas de pai em tempo <i>O</i>(log <i>m</i>) por salto; e o arquivo elite avaliado periodicamente por programação dinâmica exata neutralizou as inversões de ordenação inerentes à função aproximada, comprovadas empiricamente em 2 de cada 3 réplicas nas instâncias maiores. Como resultado, o algoritmo reduziu em média 13,32% o custo da arborescência inicial de Chu–Liu/Edmonds, alcançou o ótimo global em todas as instâncias até <i>n</i> = 40 e obteve soluções a no máximo 0,40% do melhor valor conhecido até a maior escala testada (<i>n</i> = 500, <i>m</i> = 5.988), congelando em cerca de 13 segundos. Além disso, a análise da variante com reaquecimento demonstrou ganhos claros de estabilidade entre réplicas até <i>n</i> = 300, com redução de até 80% no desvio-padrão.</p>

<p>Como trabalhos futuros e extensão imediata para a bateria oficial de instâncias (<code>ioad01</code>–<code>ioad12</code>) sob orçamento de 300 segundos, propõe-se executar uma calibração fatorial sistemática sobre (<i>r</i>, &kappa;, <i>p<sub>f</sub></i>) com ao menos dez réplicas por instância, investigar estratégias de múltiplas partidas independentes (<i>multi-start</i>) frente ao reaquecimento em instâncias com <i>n</i> = 500, e incorporar a separação dinâmica de cortes dirigidos de (<i>F</i><sub>2</sub>) juntamente com desigualdades de cobertura da mochila diretamente em um esquema completo de <i>branch-and-cut</i>.</p>

<h2>Declaração sobre o Uso de Inteligência Artificial</h2>

<div class="ai-box">
  <p>Em conformidade com as diretrizes da disciplina INF05010, declaro que ferramentas de inteligência artificial generativa (assistentes baseados em modelos de linguagem) foram utilizadas como apoio durante a preparação deste trabalho nas seguintes atividades: auxílio na implementação modular em C++17 e Python dos algoritmos previamente especificados pelo autor na formulação matemática e na proposta da meta-heurística; elaboração de scripts automatizados de testes unitários, validação experimental e geração dos gráficos estatísticos; revisão redacional de clareza, coesão e adequação ao formato SOBRAPO; e diagramação final deste documento em PDF.</p>
  <p>Todas as decisões de modelagem matemática, escolhas algorítmicas, demonstrações teóricas, parâmetros experimentais e interpretações de resultados são de inteira responsabilidade do autor. Todo código-fonte gerado ou assistido por IA foi compilado, inspecionado, submetido a testes unitários exaustivos e auditado por um verificador independente que confirmou a validade e o custo exato de 100% das soluções reportadas neste relatório.</p>
</div>

<h2>Referências</h2>

<p class="ref-item">[1] Chu, Y. J., e Liu, T. H. (1965). On the shortest arborescence of a directed graph. <i>Scientia Sinica</i>, 14(10), 1396–1400.</p>

<p class="ref-item">[2] Edmonds, J. (1967). Optimum branchings. <i>Journal of Research of the National Bureau of Standards — Section B</i>, 71B(4), 233–240.</p>

<p class="ref-item">[3] Fenwick, P. M. (1994). A new data structure for cumulative frequency tables. <i>Software: Practice and Experience</i>, 24(3), 327–336.</p>

<p class="ref-item">[4] Huangfu, Q., e Hall, J. A. J. (2018). Parallelizing the dual revised simplex method. <i>Mathematical Programming Computation</i>, 10(1), 119–142.</p>

<p class="ref-item">[5] Kellerer, H., Pferschy, U., e Pisinger, D. (2004). <i>Knapsack Problems</i>. Springer-Verlag, Berlim.</p>

<p class="ref-item">[6] Kirkpatrick, S., Gelatt, C. D., e Vecchi, M. P. (1983). Optimization by simulated annealing. <i>Science</i>, 220(4598), 671–680.</p>

<p class="ref-item">[7] Metropolis, N., Rosenbluth, A. W., Rosenbluth, M. N., Teller, A. H., e Teller, E. (1953). Equation of state calculations by fast computing machines. <i>The Journal of Chemical Physics</i>, 21(6), 1087–1092.</p>

<p class="ref-item">[8] Universidade Federal do Rio Grande do Sul — Instituto de Informática (2026). <i>Notas de Aula de INF05010 — Otimização Combinatória</i>. Porto Alegre, RS.</p>

</body>
</html>
"""
    html = (
        html.replace("__T1_ROWS__", "".join(t1_rows))
            .replace("__T2_ROWS__", "".join(t2_rows))
            .replace("__T3_ROWS__", "".join(t3_rows))
            .replace("__U1__", u1)
            .replace("__U2__", u2)
            .replace("__U3__", u3)
    )
    return html


def find_chrome() -> Path:
    for p in CHROME_PATHS:
        if p.exists():
            return p
    raise FileNotFoundError("Nenhum executável do Chrome ou Edge encontrado para renderizar o PDF.")


def main():
    root = Path(__file__).resolve().parent.parent
    rows = load_all_metrics(root)
    fig_dir = root / "build" / "report_figs"
    fig1, fig2, fig3 = generate_consistent_30s_figures(rows, fig_dir)

    html = build_html(rows, fig1, fig2, fig3)
    html_path = root / "build" / "relatorio_sobrapo.html"
    html_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(html, encoding="utf-8")

    pdf_path = root / "Relatorio_IOAD_SOBRAPO.pdf"
    chrome = find_chrome()
    cmd = [
        str(chrome),
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path}",
        html_path.as_uri(),
    ]
    subprocess.run(cmd, check=True)
    print(f"PDF gerado com sucesso em: {pdf_path}")


if __name__ == "__main__":
    main()
