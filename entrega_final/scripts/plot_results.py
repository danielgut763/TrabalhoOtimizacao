#!/usr/bin/env python3
"""
Gera gráficos individuais (prontos para slides) resumindo os resultados do SA (IOAD):
  1) imagens/06_qualidade_sa_vs_inicial.png      (limite 8s)
  2) imagens/06_qualidade_sa_vs_inicial_30s.png  (limite 30s — todas resfriaram)
  3) imagens/07_arquivo_elite_discrepancia.png
  4) imagens/08_efeito_reaquecimento.png

Lê diretamente de results/summary.csv e results_30s/.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np


C_BG = "#F8FAFC"
C_DARK = "#0F172A"
C_MUTED = "#475569"
C_INIT = "#94A3B8"
C_SA = "#0D9488"
C_SA_WARN = "#F59E0B"
C_BLUE = "#2563EB"
C_CORAL = "#E11D48"
C_REHEAT = "#059669"


def load_summary(csv_path: Path):
    by_n = {}
    with csv_path.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            n = int(row["n"])
            variant = row["variant"]
            by_n.setdefault(n, {})[variant] = {
                "instance": row["instance"],
                "init": float(row["init_exact_rep0"]),
                "best": float(row["best_cost"]),
                "mean": float(row["mean_cost"]),
                "std": float(row["std_cost"]),
                "bkv": float(row["bkv"]),
                "dev_best": float(row["dev_best_bkv_pct"]),
                "dev_mean": float(row["dev_mean_bkv_pct"]),
                "t_best": float(row["mean_time_to_best_s"]),
                "t_total": float(row["mean_total_time_s"]),
                "tau": float(row["mean_kendall_tau"]),
                "rank_disc": int(row["rank_discrepancy_runs"]),
            }
    return dict(sorted(by_n.items()))


def setup_fig(title: str, subtitle: str, footer: str):
    fig, ax = plt.subplots(figsize=(8.6, 5.6), dpi=220, facecolor=C_BG)
    fig.subplots_adjust(left=0.105, right=0.965, top=0.81, bottom=0.175)

    ax.set_facecolor("#FFFFFF")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#CBD5E1")
    ax.spines["bottom"].set_color("#CBD5E1")
    ax.tick_params(colors="#334155", labelsize=10.5)
    ax.yaxis.grid(True, linestyle="--", linewidth=0.75, alpha=0.6, color="#CBD5E1")
    ax.set_axisbelow(True)

    fig.text(0.5, 0.935, title, ha="center", va="center",
             fontsize=15.0, fontweight="bold", color=C_DARK)
    fig.text(0.5, 0.875, subtitle, ha="center", va="center",
             fontsize=10.1, color=C_MUTED)
    fig.text(0.5, 0.045, footer, ha="center", va="center",
             fontsize=9.2, color=C_MUTED, style="italic")
    return fig, ax


def plot_1_quality(data: dict, out_path: Path):
    ns = list(data.keys())
    labels = [f"n={n}" for n in ns]
    x = np.arange(len(ns))

    fig, ax = setup_fig(
        title="Qualidade do Simulated Annealing vs. Chute Inicial",
        subtitle="Desvio acima do ótimo / BKV (%)  •  Instâncias sintéticas (limite rápido: 8s)",
        footer="Crava o ótimo até n=40 e fica a ≤ 0,40% até n=300 (reduzindo 13%–15% sobre Chu–Liu/Edmonds)",
    )

    init_dev = [100.0 * (data[n]["SA_ref"]["init"] - data[n]["SA_ref"]["bkv"]) / data[n]["SA_ref"]["bkv"] for n in ns]
    sa_best_dev = [min(data[n]["SA_ref"]["dev_best"], data[n]["SA_reheat"]["dev_best"]) for n in ns]

    w = 0.37
    bars_init = ax.bar(x - w / 2, init_dev, width=w, color=C_INIT, edgecolor="none",
                       label="Inicial (Chu–Liu/Edmonds)", zorder=3)
    sa_colors = [C_SA if n < 500 else C_SA_WARN for n in ns]
    bars_sa = ax.bar(x + w / 2, sa_best_dev, width=w, color=sa_colors, edgecolor="none",
                     label="SA — Melhor Custo Exato", zorder=3)

    for b, val in zip(bars_init, init_dev):
        ax.text(b.get_x() + b.get_width() / 2, val + 0.35, f"{val:.1f}%",
                ha="center", va="bottom", fontsize=9.0, color="#475569", fontweight="bold")

    for i, (b, val) in enumerate(zip(bars_sa, sa_best_dev)):
        lbl = f"{val:.2f}%" if val > 0 else "0%"
        if ns[i] == 500:
            lbl = f"{val:.2f}%*"
        col = "#0F766E" if ns[i] < 500 else "#B45309"
        ax.text(b.get_x() + b.get_width() / 2, val + 0.35, lbl,
                ha="center", va="bottom", fontsize=9.0, color=col, fontweight="bold")

    ax.annotate(
        "*Cortou em 8s\n(ainda esfriando)",
        xy=(x[-1] + w / 2, sa_best_dev[-1] + 1.55),
        xytext=(x[-1] + 0.42, 11.0),
        fontsize=9.2, fontweight="bold", color="#92400E",
        ha="right",
        bbox=dict(boxstyle="round,pad=0.38", facecolor="#FEF3C7", edgecolor="#F59E0B", lw=1.1),
        arrowprops=dict(arrowstyle="->", color="#D97706", lw=1.4, connectionstyle="arc3,rad=0.12"),
        zorder=6,
    )

    ax.set_ylabel("Desvio acima do Ótimo / BKV (%)", fontsize=10.5, fontweight="bold", color="#334155")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_xlim(-0.55, len(ns) - 0.35)
    ax.set_ylim(0, 22.8)
    ax.legend(loc="upper left", frameon=True, facecolor="#FFFFFF", edgecolor="#E2E8F0", fontsize=9.5)

    fig.savefig(out_path, dpi=220, facecolor=C_BG)
    plt.close(fig)


def plot_1_quality_30s(data: dict, results_30s_dir: Path, out_path: Path):
    ns = list(data.keys())
    labels = [f"n={n}" for n in ns]
    x = np.arange(len(ns))

    run_dicts = [json.load(p.open()) for p in sorted(results_30s_dir.glob("synth_large_500_SA_*_rep*.json"))]
    best_500_30s = min(d["best_exact_cost"] for d in run_dicts)
    bkv_500 = data[500]["SA_ref"]["bkv"]
    dev_500_30s = 100.0 * (best_500_30s - bkv_500) / bkv_500
    t_500_30s = min(d["total_time"] for d in run_dicts if d["best_exact_cost"] == best_500_30s)

    fig, ax = setup_fig(
        title="Qualidade do Simulated Annealing vs. Chute Inicial (Limite 30s)",
        subtitle="Desvio acima do ótimo / BKV (%)  •  Todas as instâncias completaram o resfriamento natural",
        footer="Crava o ótimo até n=40 e fica a ≤ 0,40% em TODAS as instâncias até n=500 (reduzindo até 15,9% sobre o chute inicial)",
    )

    init_dev = [100.0 * (data[n]["SA_ref"]["init"] - data[n]["SA_ref"]["bkv"]) / data[n]["SA_ref"]["bkv"] for n in ns]
    sa_best_dev = [
        dev_500_30s if n == 500 else min(data[n]["SA_ref"]["dev_best"], data[n]["SA_reheat"]["dev_best"])
        for n in ns
    ]

    w = 0.37
    bars_init = ax.bar(x - w / 2, init_dev, width=w, color=C_INIT, edgecolor="none",
                       label="Inicial (Chu–Liu/Edmonds)", zorder=3)
    bars_sa = ax.bar(x + w / 2, sa_best_dev, width=w, color=C_SA, edgecolor="none",
                     label="SA — Melhor Custo Exato (limite 30s)", zorder=3)

    for b, val in zip(bars_init, init_dev):
        ax.text(b.get_x() + b.get_width() / 2, val + 0.35, f"{val:.1f}%",
                ha="center", va="bottom", fontsize=9.0, color="#475569", fontweight="bold")

    for b, val in zip(bars_sa, sa_best_dev):
        lbl = f"{val:.2f}%" if val > 0 else "0%"
        ax.text(b.get_x() + b.get_width() / 2, val + 0.35, lbl,
                ha="center", va="bottom", fontsize=9.0, color="#0F766E", fontweight="bold")

    ax.annotate(
        f"Congelou em {t_500_30s:.1f}s!\nCaiu de 3,76% (8s)\npara {dev_500_30s:.2f}%!",
        xy=(x[-1] + w / 2, sa_best_dev[-1] + 1.55),
        xytext=(x[-1] + 0.42, 10.6),
        fontsize=9.1, fontweight="bold", color="#065F46",
        ha="right",
        bbox=dict(boxstyle="round,pad=0.38", facecolor="#D1FAE5", edgecolor="#10B981", lw=1.1),
        arrowprops=dict(arrowstyle="->", color="#059669", lw=1.4, connectionstyle="arc3,rad=0.14"),
        zorder=6,
    )

    ax.set_ylabel("Desvio acima do Ótimo / BKV (%)", fontsize=10.5, fontweight="bold", color="#334155")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_xlim(-0.55, len(ns) - 0.35)
    ax.set_ylim(0, 22.8)
    ax.legend(loc="upper left", frameon=True, facecolor="#FFFFFF", edgecolor="#E2E8F0", fontsize=9.5)

    fig.savefig(out_path, dpi=220, facecolor=C_BG)
    plt.close(fig)


def plot_2_elite(data: dict, out_path: Path):
    ns = list(data.keys())
    labels = [f"n={n}" for n in ns]
    x = np.arange(len(ns))

    fig, ax = setup_fig(
        title="Por que usar Arquivo Elite + DP Exata?",
        subtitle="Correlação de ranking (τ de Kendall) e discrepância no topo entre f̃ gulosa e custo exato",
        footer="Em 2 de cada 3 rodadas grandes (n=100, 300, 500), a melhor árvore real NÃO era a #1 na conta rápida",
    )

    tau_vals = [0.5 * (data[n]["SA_ref"]["tau"] + data[n]["SA_reheat"]["tau"]) for n in ns]
    disc_vals = [data[n]["SA_ref"]["rank_disc"] for n in ns]
    bar_cols = [C_CORAL if d > 0 else C_BLUE for d in disc_vals]

    bars_tau = ax.bar(x, tau_vals, width=0.58, color=bar_cols, alpha=0.90, zorder=3)
    ax.axhline(1.0, color="#64748B", linestyle=":", linewidth=1.4, zorder=2)
    ax.text(len(ns) - 0.48, 1.018, "Ranking perfeito (τ = 1,0)", ha="right",
            fontsize=9.0, color="#64748B", fontweight="bold")

    for b, tau, d in zip(bars_tau, tau_vals, disc_vals):
        cx = b.get_x() + b.get_width() / 2
        ax.text(cx, tau - 0.055, f"{tau:.2f}", ha="center", va="top",
                fontsize=9.8, color="#FFFFFF", fontweight="bold")
        if d > 0:
            ax.text(
                cx, tau + 0.032, f"{d}/3",
                ha="center", va="bottom", fontsize=9.4, fontweight="bold", color="#9F1239",
                bbox=dict(boxstyle="round,pad=0.25", facecolor="#FFE4E6", edgecolor="#FB7185", lw=1.0),
            )
        else:
            ax.text(cx, tau + 0.010, "0/3", ha="center", va="bottom",
                    fontsize=8.6, color="#475569")

    p_disc = mpatches.Patch(color=C_CORAL, alpha=0.9, label="Discrepância 2/3 (melhor exata ≠ #1 gulosa)")
    p_ok = mpatches.Patch(color=C_BLUE, alpha=0.9, label="Sem discrepância no topo (0/3)")
    ax.legend(handles=[p_disc, p_ok], loc="upper left", frameon=True,
              facecolor="#FFFFFF", edgecolor="#E2E8F0", fontsize=9.2)

    ax.set_ylabel("Correlação de Ranking (τ de Kendall)", fontsize=10.5, fontweight="bold", color="#334155")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 1.25)

    fig.savefig(out_path, dpi=220, facecolor=C_BG)
    plt.close(fig)


def plot_3_reheat(data: dict, out_path: Path):
    ns_rh = [40, 100, 200, 300]
    x = np.arange(len(ns_rh))
    w = 0.34

    fig, ax = setup_fig(
        title="Efeito do Reaquecimento na Consistência (Média ± DP)",
        subtitle="SA Referência vs. SA com Reaquecimento  •  Instâncias que completaram o resfriamento",
        footer="Menores médias e barras de erro muito mais curtas  (n=15, 25: 0% ± 0% em ambos  |  n=500: cortou em 8s, 0 reheats)",
    )

    ref_mean = [data[n]["SA_ref"]["dev_mean"] for n in ns_rh]
    ref_std = [100.0 * data[n]["SA_ref"]["std"] / data[n]["SA_ref"]["bkv"] for n in ns_rh]
    reh_mean = [data[n]["SA_reheat"]["dev_mean"] for n in ns_rh]
    reh_std = [100.0 * data[n]["SA_reheat"]["std"] / data[n]["SA_reheat"]["bkv"] for n in ns_rh]

    ref_err_lo = [min(m, s) for m, s in zip(ref_mean, ref_std)]
    reh_err_lo = [min(m, s) for m, s in zip(reh_mean, reh_std)]

    b_ref = ax.bar(x - w / 2, ref_mean, width=w, color="#3B82F6", alpha=0.88,
                   yerr=[ref_err_lo, ref_std], capsize=5.5,
                   error_kw=dict(ecolor="#1E3A8A", lw=1.6, capthick=1.6),
                   label="SA Referência (sem reheat)", zorder=3)
    b_reh = ax.bar(x + w / 2, reh_mean, width=w, color=C_REHEAT, alpha=0.92,
                   yerr=[reh_err_lo, reh_std], capsize=5.5,
                   error_kw=dict(ecolor="#064E3B", lw=1.6, capthick=1.6),
                   label="SA Reaquecimento (reheat)", zorder=3)

    for b, m, s in zip(b_ref, ref_mean, ref_std):
        ax.text(b.get_x() + b.get_width() / 2, m + s + 0.025, f"{m:.2f}%",
                ha="center", va="bottom", fontsize=9.3, color="#1D4ED8", fontweight="bold")
    for b, m, s in zip(b_reh, reh_mean, reh_std):
        ax.text(b.get_x() + b.get_width() / 2, m + s + 0.025, f"{m:.2f}%",
                ha="center", va="bottom", fontsize=9.3, color="#047857", fontweight="bold")

    ax.annotate(
        "Desvio-padrão caiu 80%!\n(111,4 → 22,5)",
        xy=(x[-1] + w / 2, reh_mean[-1] + reh_std[-1] + 0.095),
        xytext=(x[-1] + 0.45, 1.13),
        fontsize=9.3, fontweight="bold", color="#065F46",
        ha="right",
        bbox=dict(boxstyle="round,pad=0.38", facecolor="#D1FAE5", edgecolor="#10B981", lw=1.1),
        arrowprops=dict(arrowstyle="->", color="#059669", lw=1.4, connectionstyle="arc3,rad=-0.16"),
        zorder=6,
    )

    ax.set_ylabel("Desvio Médio p/ BKV (%) ± 1 Desvio-Padrão", fontsize=10.5, fontweight="bold", color="#334155")
    ax.set_xticks(x)
    ax.set_xticklabels([f"n={n}" for n in ns_rh])
    ax.set_xlim(-0.55, len(ns_rh) - 0.35)
    ax.set_ylim(0, 1.32)
    ax.legend(loc="upper left", frameon=True, facecolor="#FFFFFF", edgecolor="#E2E8F0", fontsize=9.5)

    fig.savefig(out_path, dpi=220, facecolor=C_BG)
    plt.close(fig)


def main():
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Segoe UI", "Arial"]
    plt.rcParams["axes.unicode_minus"] = False

    root = Path(__file__).resolve().parent.parent
    data = load_summary(root / "results" / "summary.csv")
    img_dir = root / "imagens"
    img_dir.mkdir(parents=True, exist_ok=True)

    p1 = img_dir / "06_qualidade_sa_vs_inicial.png"
    p1_30s = img_dir / "06_qualidade_sa_vs_inicial_30s.png"
    p2 = img_dir / "07_arquivo_elite_discrepancia.png"
    p3 = img_dir / "08_efeito_reaquecimento.png"

    plot_1_quality(data, p1)
    plot_2_elite(data, p2)
    plot_3_reheat(data, p3)

    saved = [p1, p2, p3]
    results_30s_dir = root / "results_30s"
    if results_30s_dir.exists() and list(results_30s_dir.glob("synth_large_500_SA_*_rep*.json")):
        plot_1_quality_30s(data, results_30s_dir, p1_30s)
        saved.append(p1_30s)

    for p in saved:
        print(f"Salvo: {p}")


if __name__ == "__main__":
    main()
