#!/usr/bin/env python3
"""
Synthetic IOAD instance generator matching the structural properties described in
formulacao-Gustavo-Daniel.pdf and proposta-ioad-simann.pdf:
  - n offices, root q = 1 (1-based)
  - m = d * (n - 1) permissions (supporting parallel permissions between the same pair)
  - integer c_p >= 0, 0 <= c_hat_p < c_p, b_p >= 0 (including occasional free presses b_p = 0)
  - challenging trade-off where cheap-c_p arcs often have smaller savings s_p and
    more expensive-c_p arcs can have large savings s_p (making the joint arborescence +
    knapsack problem genuinely hard!).
"""

from __future__ import annotations

import argparse
import random
from pathlib import Path
from typing import List, Tuple


def generate_instance(
    n: int,
    d: int,
    seed: int,
    budget_ratio: float = 0.35,
    parallel_prob: float = 0.12,
    free_press_prob: float = 0.03,
) -> Tuple[int, int, int, int, List[Tuple[int, int, int, int, int]]]:
    rng = random.Random(seed)
    root = 1
    m = d * (n - 1)
    perms: List[Tuple[int, int, int, int, int]] = []

    # 1. Guarantee connectivity via a random spanning arborescence from root
    order = [root] + rng.sample(range(2, n + 1), n - 1)
    in_counts = {v: 0 for v in range(1, n + 1)}
    used_pairs = set()

    def make_costs(tradeoff_type: int) -> Tuple[int, int, int]:
        if tradeoff_type == 0:
            # Cheap admin cost, modest press savings
            c = rng.randint(150, 450)
            s = rng.randint(30, min(140, c - 1))
            b = rng.randint(80, 260)
        elif tradeoff_type == 1:
            # Higher admin cost, large press savings (attractive ONLY if press installed)
            c = rng.randint(350, 850)
            s = rng.randint(200, min(650, c - 1))
            b = rng.randint(150, 520)
        else:
            # Balanced
            c = rng.randint(220, 650)
            s = rng.randint(80, min(350, c - 1))
            b = rng.randint(100, 400)
        if rng.random() < free_press_prob:
            b = 0
            s = min(s, max(1, c // 5))
        c_hat = c - s
        return c, c_hat, b

    for idx in range(1, n):
        v = order[idx]
        u = order[rng.randint(0, idx - 1)]
        c, c_hat, b = make_costs(rng.choice([0, 1, 2]))
        perms.append((u, v, c, c_hat, b))
        in_counts[v] += 1
        used_pairs.add((u, v))

    # 2. Fill each non-root vertex up to in-degree d (allowing parallel permissions)
    for v in range(2, n + 1):
        while in_counts[v] < d:
            if rng.random() < parallel_prob and used_pairs:
                # Pick an existing tail entering v if available to create a parallel permission
                cands = [u for (u, h) in used_pairs if h == v]
                u = rng.choice(cands) if cands else rng.choice([x for x in range(1, n + 1) if x != v])
            else:
                u = rng.choice([x for x in range(1, n + 1) if x != v])
            c, c_hat, b = make_costs(rng.choice([0, 1, 2]))
            perms.append((u, v, c, c_hat, b))
            in_counts[v] += 1
            used_pairs.add((u, v))

    rng.shuffle(perms)

    # Set budget B to roughly budget_ratio * (n - 1) * avg_b
    avg_b = sum(p[4] for p in perms) / max(1, len(perms))
    B = max(1, int(round(budget_ratio * (n - 1) * avg_b)))
    return n, len(perms), root, B, perms


def save_instance(path: Path, n: int, m: int, root: int, B: int, perms: List[Tuple[int, int, int, int, int]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        f.write(f"# Synthetic IOAD instance: n={n}, m={m}, root={root}, B={B}\n")
        f.write(f"{n} {m} {root} {B}\n")
        for u, v, c, c_hat, b in perms:
            f.write(f"{u} {v} {c} {c_hat} {b}\n")


def main():
    parser = argparse.ArgumentParser(description="Generate synthetic IOAD benchmark instances")
    parser.add_argument("--out-dir", type=Path, default=Path("instances_synth"))
    args = parser.parse_args()

    # Small validation suite (for exact MILP comparison & F1 vs F2 LP comparison)
    # plus medium/large instances matching ioad01-ioad12 scale (n in {100, 200, 300, 500})
    specs = [
        ("synth_small_15", 15, 6, 101, 0.35),
        ("synth_small_25", 25, 6, 102, 0.35),
        ("synth_small_40", 40, 8, 103, 0.35),
        ("synth_med_100", 100, 6, 201, 0.35),
        ("synth_med_200", 200, 8, 202, 0.35),
        ("synth_large_300", 300, 10, 203, 0.35),
        ("synth_large_500", 500, 12, 204, 0.35),
    ]

    for name, n, d, seed, br in specs:
        n_, m_, root_, B_, perms_ = generate_instance(n, d, seed, budget_ratio=br)
        out_path = args.out_dir / f"{name}.txt"
        save_instance(out_path, n_, m_, root_, B_, perms_)
        print(f"Generated {out_path}: n={n_}, m={m_}, B={B_}")


if __name__ == "__main__":
    main()
