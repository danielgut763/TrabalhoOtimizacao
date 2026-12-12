#!/usr/bin/env python3
"""
Generates a clean, kid-friendly matplotlib visual diagram:
  - Left panel: Parent-Swap Move ("Troca de Pai") showing valid subtree relocation vs forbidden cycle
  - Right panel: Real results bar chart (Initial Chu-Liu/Edmonds vs SA vs MILP Optimal)
"""

from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

out_dir = Path("imagens")
out_dir.mkdir(parents=True, exist_ok=True)

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.8), dpi=160)
fig.patch.set_facecolor("white")

# ---------------- LEFT PANEL: Troca de Pai ----------------
ax1.set_xlim(0, 10)
ax1.set_ylim(0, 10)
ax1.axis("off")
ax1.set_title("O Movimento 'Troca de Pai' (Como o SA muda o mapa)", fontsize=13, fontweight="bold", color="#1e293b", pad=12)

# Helper to draw node
def draw_node(ax, x, y, label, color="#3b82f6", text_color="white", r=0.45):
    c = patches.Circle((x, y), r, facecolor=color, edgecolor="#0f172a", linewidth=2, zorder=4)
    ax.add_patch(c)
    ax.text(x, y, label, ha="center", va="center", fontsize=11, fontweight="bold", color=text_color, zorder=5)

def draw_arrow(ax, x1, y1, x2, y2, color="#334155", ls="-", lw=2.2, rad=0.0):
    ax.annotate(
        "",
        xy=(x2, y2),
        xytext=(x1, y1),
        arrowprops=dict(
            arrowstyle="-|>,head_length=0.6,head_width=0.35",
            color=color,
            lw=lw,
            linestyle=ls,
            shrinkA=16,
            shrinkB=16,
            connectionstyle=f"arc3,rad={rad}",
        ),
        zorder=3,
    )

# Sub-box 1: Valid move
box1 = patches.FancyBboxPatch((0.2, 5.0), 9.6, 4.5, boxstyle="round,pad=0.2", facecolor="#f0fdf4", edgecolor="#22c55e", lw=2)
ax1.add_patch(box1)
ax1.text(5.0, 9.25, "MOVIMENTO VALIDO: trocar pai do escritorio 4 (de 2 para 3)", ha="center", va="center", fontsize=10, fontweight="bold", color="#15803d")

# Before tree (left half of box1)
draw_node(ax1, 2.3, 8.45, "q", color="#f59e0b", text_color="#0f172a")
draw_node(ax1, 1.3, 7.35, "2")
draw_node(ax1, 3.3, 7.35, "3")
draw_node(ax1, 1.3, 6.20, "4", color="#10b981")
draw_node(ax1, 2.5, 6.20, "5", color="#10b981")
draw_arrow(ax1, 2.3, 8.45, 1.3, 7.35)
draw_arrow(ax1, 2.3, 8.45, 3.3, 7.35)
draw_arrow(ax1, 1.3, 7.35, 1.3, 6.20, color="#dc2626", ls="--")
draw_arrow(ax1, 1.3, 6.20, 2.5, 6.20, color="#059669")
ax1.text(2.3, 5.28, "Antes", ha="center", fontsize=9.5, color="#475569", fontweight="bold")

# Big transition arrow
ax1.annotate("", xy=(5.7, 7.25), xytext=(4.3, 7.25), arrowprops=dict(arrowstyle="->,head_width=0.4", color="#16a34a", lw=3))
ax1.text(5.0, 7.75, "Troca 2->4\npor 3->4", ha="center", fontsize=8.5, color="#15803d", fontweight="bold")

# After tree (right half of box1)
draw_node(ax1, 7.6, 8.45, "q", color="#f59e0b", text_color="#0f172a")
draw_node(ax1, 6.6, 7.35, "2")
draw_node(ax1, 8.6, 7.35, "3")
draw_node(ax1, 8.6, 6.20, "4", color="#10b981")
draw_node(ax1, 7.3, 6.20, "5", color="#10b981")
draw_arrow(ax1, 7.6, 8.45, 6.6, 7.35)
draw_arrow(ax1, 7.6, 8.45, 8.6, 7.35)
draw_arrow(ax1, 8.6, 7.35, 8.6, 6.20, color="#16a34a", lw=2.8)
draw_arrow(ax1, 8.6, 6.20, 7.3, 6.20, color="#059669")
ax1.text(7.6, 5.28, "Depois (5 veio junto com 4!)", ha="center", fontsize=9.5, color="#15803d", fontweight="bold")

# Sub-box 2: Invalid move (Cycle!)
box2 = patches.FancyBboxPatch((0.2, 0.3), 9.6, 4.2, boxstyle="round,pad=0.2", facecolor="#fef2f2", edgecolor="#ef4444", lw=2)
ax1.add_patch(box2)
ax1.text(5.0, 4.15, "MOVIMENTO INVALIDO: tentar colocar 5 (filho de 4!) como pai de 4", ha="center", va="center", fontsize=10, fontweight="bold", color="#b91c1c")

draw_node(ax1, 2.5, 3.2, "q", color="#f59e0b", text_color="#0f172a")
draw_node(ax1, 1.5, 2.0, "2")
draw_node(ax1, 3.5, 2.0, "3")
draw_node(ax1, 2.0, 1.0, "4", color="#ef4444")
draw_node(ax1, 3.6, 1.0, "5", color="#ef4444")
draw_arrow(ax1, 2.5, 3.2, 1.5, 2.0)
draw_arrow(ax1, 2.5, 3.2, 3.5, 2.0)
draw_arrow(ax1, 2.0, 1.0, 3.6, 1.0, color="#dc2626", lw=2.5, rad=0.25)
draw_arrow(ax1, 3.6, 1.0, 2.0, 1.0, color="#dc2626", lw=2.5, ls="--", rad=0.25)

ax1.text(
    7.0,
    2.1,
    "Subindo de 5 ate a raiz:\n"
    "5 -> 4  (BATEU NO PROPRIO 4!)\n\n"
    "Isso cria um ciclo 4 <-> 5\n"
    "desconectado do castelo q!\n\n"
    "Regra do SA: conta como salto\n"
    "sem mexer (mantem sorteio justo!).",
    ha="center",
    va="center",
    fontsize=9.3,
    color="#7f1d1d",
    bbox=dict(boxstyle="round,pad=0.45", facecolor="white", edgecolor="#fca5a5"),
)

# ---------------- RIGHT PANEL: Real Results ----------------
labels = ["15 esc.", "25 esc.", "40 esc.", "100 esc.", "200 esc.", "300 esc."]
init_vals = np.array([2631, 4497, 6806, 15942, 32095, 43545], dtype=float)
sa_vals   = np.array([2457, 3801, 5825, 13933, 27739, 37141], dtype=float)
opt_vals  = np.array([2457, 3801, 5825, 13929, 27628, 36992], dtype=float)

# Normalize as % relative to MILP optimal (100% = optimal!)
init_pct = 100.0 * init_vals / opt_vals
sa_pct   = 100.0 * sa_vals / opt_vals
opt_pct  = np.full_like(opt_vals, 100.0)

x = np.arange(len(labels))
w = 0.27

b1 = ax2.bar(x - w, init_pct, width=w, label="Inicio (so Chu-Liu/Edmonds)", color="#94a3b8", edgecolor="#334155")
b2 = ax2.bar(x,     sa_pct,   width=w, label="Nosso Simulated Annealing",   color="#3b82f6", edgecolor="#1d4ed8")
b3 = ax2.bar(x + w, opt_pct,  width=w, label="Otimo Exato (MILP F1)",       color="#10b981", edgecolor="#047857")

ax2.axhline(100.0, color="#047857", linestyle=":", linewidth=1.3, alpha=0.8)
ax2.set_ylim(95, 124)
ax2.set_xticks(x)
ax2.set_xticklabels(labels, fontsize=10, fontweight="bold")
ax2.set_ylabel("Custo relativo ao Otimo Exato (100% = perfeito!)", fontsize=10, fontweight="bold", color="#1e293b")
ax2.set_title("Resultados Reais: Quanto nosso SA chegou perto do Otimo!", fontsize=12.5, fontweight="bold", color="#1e293b", pad=12)
ax2.legend(loc="upper right", fontsize=9.2, frameon=True)
ax2.grid(axis="y", linestyle="--", alpha=0.35)

for bar in b1:
    h = bar.get_height()
    ax2.text(bar.get_x() + bar.get_width() / 2, h + 0.5, f"+{h-100:.1f}%", ha="center", va="bottom", fontsize=7.8, color="#475569", fontweight="bold")
for bar in b2:
    h = bar.get_height()
    txt = "0.0%" if abs(h - 100.0) < 0.005 else f"+{h-100:.2f}%"
    ax2.text(bar.get_x() + bar.get_width() / 2, h + 0.5, txt, ha="center", va="bottom", fontsize=7.8, color="#1d4ed8", fontweight="bold")

plt.tight_layout()
out_path = out_dir / "05_troca_de_pai_e_resultados.png"
plt.savefig(out_path, dpi=160)
print(f"Saved {out_path}")
