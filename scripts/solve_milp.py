#!/usr/bin/env python3
"""
Exact MILP solver (Formulation F1) and Directed-Cut LP relaxation (Formulation F2)
for the Imperial Office of Authentic Documents (IOAD) problem.

Uses SciPy's HiGHS backend (scipy.optimize.milp and scipy.optimize.linprog),
implementing all preprocessing and strengthening reductions from
formulacao-Gustavo-Daniel.pdf.
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
from scipy.sparse import csc_matrix, lil_matrix


@dataclass
class Permission:
    pid: int       # 0-based index
    tail: int      # 0-based origin t(p)
    head: int      # 0-based destination h(p)
    c: int         # administrative cost
    c_hat: int     # reduced cost with press
    b: int         # press installation cost

    @property
    def s(self) -> int:
        return self.c - self.c_hat


@dataclass
class Instance:
    n: int
    m: int
    root: int
    B: int
    index_base: int
    perms: List[Permission]


def read_instance(path: Path) -> Instance:
    lines: List[str] = []
    with path.open("r", encoding="utf-8") as f:
        for raw in f:
            s = raw.strip()
            if not s or s.startswith("#"):
                continue
            lines.append(s)
    if not lines:
        raise ValueError(f"Empty instance file: {path}")

    n, m, raw_root, B = map(int, lines[0].split())
    if len(lines) < m + 1:
        raise ValueError(f"Expected {m} permission lines, found {len(lines) - 1}")

    raw_arcs = []
    seen_zero = (raw_root == 0)
    for i in range(m):
        u, v, c, c_hat, b = map(int, lines[i + 1].split())
        if u == 0 or v == 0:
            seen_zero = True
        raw_arcs.append((u, v, c, c_hat, b))

    base = 0 if seen_zero else 1
    root = raw_root - base
    perms = [
        Permission(pid=i, tail=u - base, head=v - base, c=c, c_hat=c_hat, b=b)
        for i, (u, v, c, c_hat, b) in enumerate(raw_arcs)
    ]
    return Instance(n=n, m=m, root=root, B=B, index_base=base, perms=perms)


def write_solution(path: Path, inst: Instance, feasible: bool, cost: int, F: List[int], I: List[int]) -> None:
    with path.open("w", encoding="utf-8") as f:
        if not feasible:
            f.write("INFEASIBLE\n")
            return
        f.write(f"{cost}\n")
        f.write(f"{len(F)} {len(I)}\n")
        f.write(" ".join(str(p + inst.index_base) for p in sorted(F)) + "\n")
        f.write(" ".join(str(p + inst.index_base) for p in sorted(I)) + "\n")


def preprocess_permissions(inst: Instance) -> Tuple[List[Permission], Dict[str, int]]:
    """
    Applies exact preprocessing reductions from formulacao-Gustavo-Daniel.pdf:
      1. Remove arcs entering root q (h(p) = q) and self-loops (t(p) = h(p)).
      2. Remove dominated parallel arcs: if t(p)=t(p'), h(p)=h(p'), c_p <= c_{p'},
         c_hat_p <= c_hat_{p'}, and b_p <= b_{p'}, discard p'.
    Also reports counts of free presses (b_p = 0) and unaffordable presses (b_p > B).
    """
    removed_root_or_loop = 0
    by_pair: Dict[Tuple[int, int], List[Permission]] = collections.defaultdict(list)
    for p in inst.perms:
        if p.head == inst.root or p.tail == p.head:
            removed_root_or_loop += 1
            continue
        by_pair[(p.tail, p.head)].append(p)

    kept: List[Permission] = []
    removed_dominated = 0
    for _, group in by_pair.items():
        if len(group) == 1:
            kept.append(group[0])
            continue
        # Sort by (c, c_hat, b, pid) so dominating arcs appear earlier
        group_sorted = sorted(group, key=lambda p: (p.c, p.c_hat, p.b, p.pid))
        non_dom: List[Permission] = []
        for cand in group_sorted:
            dominated = False
            for prev in non_dom:
                if prev.c <= cand.c and prev.c_hat <= cand.c_hat and prev.b <= cand.b:
                    dominated = True
                    break
            if dominated:
                removed_dominated += 1
            else:
                non_dom.append(cand)
        kept.extend(non_dom)

    kept.sort(key=lambda p: p.pid)
    free_presses = sum(1 for p in kept if p.b == 0)
    unaffordable_presses = sum(1 for p in kept if p.b > inst.B)
    stats = {
        "orig_m": inst.m,
        "kept_m": len(kept),
        "removed_root_or_loop": removed_root_or_loop,
        "removed_dominated": removed_dominated,
        "free_presses_b0": free_presses,
        "unaffordable_presses": unaffordable_presses,
    }
    return kept, stats


def build_f1_matrices(inst: Instance, kept: List[Permission]):
    """
    Builds sparse matrices for Formulation (F1) with strengthening:
      - x_p for each kept permission p (0 .. m'-1)
      - y_p only for permissions with 0 < b_p <= B (m' .. m'+m_y-1)
        (b_p == 0 => y_p = x_p folded into objective c_hat_p;
         b_p > B  => y_p = 0 eliminated)
      - f_p for each kept permission p (m'+m_y .. 2*m'+m_y-1)
    """
    n = inst.n
    q = inst.root
    m_k = len(kept)

    y_idx_of: Dict[int, int] = {}
    y_perms: List[int] = []
    for k, p in enumerate(kept):
        if 0 < p.b <= inst.B:
            y_idx_of[k] = len(y_perms)
            y_perms.append(k)
    m_y = len(y_perms)

    num_vars = m_k + m_y + m_k
    off_x = 0
    off_y = m_k
    off_f = m_k + m_y

    c_obj = np.zeros(num_vars, dtype=np.float64)
    lb = np.zeros(num_vars, dtype=np.float64)
    ub = np.zeros(num_vars, dtype=np.float64)
    integrality = np.zeros(num_vars, dtype=np.int32)

    for k, p in enumerate(kept):
        # x_p
        c_obj[off_x + k] = float(p.c_hat if p.b == 0 else p.c)
        ub[off_x + k] = 1.0
        integrality[off_x + k] = 1
        # f_p
        ub[off_f + k] = float(n - 1 if p.tail == q else max(0, n - 2))
        integrality[off_f + k] = 0

    for yi, k in enumerate(y_perms):
        p = kept[k]
        c_obj[off_y + yi] = float(-p.s)
        ub[off_y + yi] = 1.0
        integrality[off_y + yi] = 1

    # Count constraints:
    # 1. In-degree == 1 for j != q: (n - 1)
    # 2. Root flow emission == n - 1: 1
    # 3. Flow balance for j != q: (n - 1)
    # 4. Strengthened capacity f_p <= cap_p * x_p: m_k
    # 5. Budget sum b_p y_p <= B: 1 (if m_y > 0)
    # 6. Coupling y_p <= x_p: m_y
    num_rows = (n - 1) + 1 + (n - 1) + m_k + (1 if m_y > 0 else 0) + m_y
    A = lil_matrix((num_rows, num_vars), dtype=np.float64)
    row_lb = np.full(num_rows, -np.inf, dtype=np.float64)
    row_ub = np.full(num_rows, np.inf, dtype=np.float64)

    non_root = [j for j in range(n) if j != q]
    in_by_node: List[List[int]] = [[] for _ in range(n)]
    out_by_node: List[List[int]] = [[] for _ in range(n)]
    for k, p in enumerate(kept):
        in_by_node[p.head].append(k)
        out_by_node[p.tail].append(k)

    r = 0
    # 1. In-degree == 1
    for j in non_root:
        for k in in_by_node[j]:
            A[r, off_x + k] = 1.0
        row_lb[r] = 1.0
        row_ub[r] = 1.0
        r += 1

    # 2. Root flow emission == n - 1
    for k in out_by_node[q]:
        A[r, off_f + k] = 1.0
    row_lb[r] = float(n - 1)
    row_ub[r] = float(n - 1)
    r += 1

    # 3. Flow balance for j != q: sum_{in} f - sum_{out} f == 1
    for j in non_root:
        for k in in_by_node[j]:
            A[r, off_f + k] = 1.0
        for k in out_by_node[j]:
            A[r, off_f + k] = -1.0
        row_lb[r] = 1.0
        row_ub[r] = 1.0
        r += 1

    # 4. Capacity f_p - cap_p * x_p <= 0
    for k, p in enumerate(kept):
        cap = float(n - 1 if p.tail == q else max(0, n - 2))
        A[r, off_f + k] = 1.0
        A[r, off_x + k] = -cap
        row_ub[r] = 0.0
        r += 1

    # 5. Budget sum b_p y_p <= B
    if m_y > 0:
        for yi, k in enumerate(y_perms):
            A[r, off_y + yi] = float(kept[k].b)
        row_ub[r] = float(inst.B)
        r += 1

    # 6. Coupling y_p - x_p <= 0
    for yi, k in enumerate(y_perms):
        A[r, off_y + yi] = 1.0
        A[r, off_x + k] = -1.0
        row_ub[r] = 0.0
        r += 1

    meta = {
        "off_x": off_x,
        "off_y": off_y,
        "off_f": off_f,
        "m_k": m_k,
        "m_y": m_y,
        "y_idx_of": y_idx_of,
        "y_perms": y_perms,
        "num_vars": num_vars,
        "num_rows": num_rows,
    }
    return c_obj, csc_matrix(A), row_lb, row_ub, lb, ub, integrality, meta


def solve_f1_milp(inst: Instance, time_limit: float = 300.0) -> Dict:
    t0 = time.perf_counter()
    kept, prep_stats = preprocess_permissions(inst)
    c_obj, A, row_lb, row_ub, lb, ub, integrality, meta = build_f1_matrices(inst, kept)

    # First solve LP relaxation of (F1)
    t_lp0 = time.perf_counter()
    eq_mask = (row_lb == row_ub)
    ub_mask = ~eq_mask
    res_lp = linprog(
        c=c_obj,
        A_ub=A[ub_mask],
        b_ub=row_ub[ub_mask],
        A_eq=A[eq_mask],
        b_eq=row_lb[eq_mask],
        bounds=list(zip(lb, ub)),
        method="highs",
    )
    t_lp = time.perf_counter() - t_lp0
    lp_f1 = float(res_lp.fun) if res_lp.success else None

    # Solve MILP (F1) with HiGHS
    constraints = LinearConstraint(A, row_lb, row_ub)
    bounds = Bounds(lb, ub)
    options = {"time_limit": time_limit, "disp": False}
    t_milp0 = time.perf_counter()
    res = milp(c=c_obj, integrality=integrality, bounds=bounds, constraints=constraints, options=options)
    t_milp = time.perf_counter() - t_milp0

    out = {
        "preprocessing": prep_stats,
        "num_vars": meta["num_vars"],
        "num_bin_vars": meta["m_k"] + meta["m_y"],
        "num_cont_vars": meta["m_k"],
        "num_constraints": meta["num_rows"],
        "lp_f1": lp_f1,
        "lp_f1_time": t_lp,
        "milp_status": int(res.status),
        "milp_message": str(res.message),
        "milp_time": t_milp,
        "total_time": time.perf_counter() - t0,
        "feasible": False,
        "best_cost": None,
        "best_bound": None,
        "gap": None,
        "F": [],
        "I": [],
    }

    if hasattr(res, "mip_dual_bound") and res.mip_dual_bound is not None:
        out["best_bound"] = float(res.mip_dual_bound)
    if hasattr(res, "mip_gap") and res.mip_gap is not None:
        out["gap"] = float(res.mip_gap)

    if res.x is not None:
        x_val = res.x
        F: List[int] = []
        I: List[int] = []
        off_x = meta["off_x"]
        off_y = meta["off_y"]
        y_idx_of = meta["y_idx_of"]
        exact_cost = 0
        for k, p in enumerate(kept):
            if x_val[off_x + k] > 0.5:
                F.append(p.pid)
                if p.b == 0:
                    I.append(p.pid)
                    exact_cost += p.c_hat
                elif k in y_idx_of and x_val[off_y + y_idx_of[k]] > 0.5:
                    I.append(p.pid)
                    exact_cost += p.c_hat
                else:
                    exact_cost += p.c
        out["feasible"] = True
        out["best_cost"] = int(exact_cost)
        out["F"] = sorted(F)
        out["I"] = sorted(I)
        if out["best_bound"] is not None and exact_cost > 0 and out["gap"] is None:
            out["gap"] = max(0.0, (exact_cost - out["best_bound"]) / exact_cost)
    return out


# ---------------------------------------------------------------------------
# Dinic Max-Flow / Min-Cut for separating directed cuts in Formulation (F2)
# ---------------------------------------------------------------------------

class Dinic:
    def __init__(self, n: int):
        self.n = n
        self.adj: List[List[List]] = [[] for _ in range(n)]

    def add_edge(self, u: int, v: int, cap: float) -> None:
        if cap <= 1e-12:
            return
        fwd = [v, cap, len(self.adj[v])]
        rev = [u, 0.0, len(self.adj[u])]
        self.adj[u].append(fwd)
        self.adj[v].append(rev)

    def max_flow_min_cut(self, s: int, t: int) -> Tuple[float, List[bool]]:
        flow = 0.0
        eps = 1e-11
        while True:
            level = [-1] * self.n
            level[s] = 0
            q = collections.deque([s])
            while q:
                u = q.popleft()
                for v, cap, _ in self.adj[u]:
                    if cap > eps and level[v] == -1:
                        level[v] = level[u] + 1
                        q.append(v)
            if level[t] == -1:
                break

            it = [0] * self.n

            def dfs(u: int, pushed: float) -> float:
                if u == t or pushed <= eps:
                    return pushed
                while it[u] < len(self.adj[u]):
                    e = self.adj[u][it[u]]
                    v, cap, rev_idx = e
                    if cap > eps and level[v] == level[u] + 1:
                        tr = dfs(v, min(pushed, cap))
                        if tr > eps:
                            e[1] -= tr
                            self.adj[v][rev_idx][1] += tr
                            return tr
                    it[u] += 1
                return 0.0

            while True:
                pushed = dfs(s, 1e18)
                if pushed <= eps:
                    break
                flow += pushed

        # Reachable from s in residual graph => side containing root q
        reachable = [False] * self.n
        reachable[s] = True
        q = collections.deque([s])
        while q:
            u = q.popleft()
            for v, cap, _ in self.adj[u]:
                if cap > eps and not reachable[v]:
                    reachable[v] = True
                    q.append(v)
        return flow, reachable


def solve_f2_lp_relaxation(inst: Instance, max_rounds: int = 200) -> Dict:
    """
    Computes the exact LP relaxation of Formulation (F2) by dynamic separation
    of directed cut inequalities:
        sum_{p in delta^-(S)} x_p >= 1,  for all nonempty S subseteq E \\ {q}.
    """
    t0 = time.perf_counter()
    kept, _ = preprocess_permissions(inst)
    n = inst.n
    q = inst.root
    m_k = len(kept)

    y_perms = [k for k, p in enumerate(kept) if 0 < p.b <= inst.B]
    m_y = len(y_perms)
    num_vars = m_k + m_y

    c_obj = np.zeros(num_vars, dtype=np.float64)
    for k, p in enumerate(kept):
        c_obj[k] = float(p.c_hat if p.b == 0 else p.c)
    for yi, k in enumerate(y_perms):
        c_obj[m_k + yi] = float(-kept[k].s)

    bounds = [(0.0, 1.0)] * num_vars

    # Equality: in-degree == 1 for j != q
    non_root = [j for j in range(n) if j != q]
    A_eq = lil_matrix((len(non_root), num_vars), dtype=np.float64)
    b_eq = np.ones(len(non_root), dtype=np.float64)
    for r, j in enumerate(non_root):
        for k, p in enumerate(kept):
            if p.head == j:
                A_eq[r, k] = 1.0
    A_eq_csc = csc_matrix(A_eq)

    # Initial inequalities: budget + coupling y_p <= x_p
    ub_rows_idx: List[List[Tuple[int, float]]] = []
    b_ub_list: List[float] = []

    if m_y > 0:
        ub_rows_idx.append([(m_k + yi, float(kept[k].b)) for yi, k in enumerate(y_perms)])
        b_ub_list.append(float(inst.B))
        for yi, k in enumerate(y_perms):
            ub_rows_idx.append([(m_k + yi, 1.0), (k, -1.0)])
            b_ub_list.append(0.0)

    seen_cuts = set()
    cuts_added = 0
    rounds = 0
    lp_val = None

    while rounds < max_rounds:
        rounds += 1
        A_ub = lil_matrix((len(ub_rows_idx), num_vars), dtype=np.float64)
        for r, entries in enumerate(ub_rows_idx):
            for col, val in entries:
                A_ub[r, col] = val
        res = linprog(
            c=c_obj,
            A_ub=csc_matrix(A_ub),
            b_ub=np.array(b_ub_list, dtype=np.float64),
            A_eq=A_eq_csc,
            b_eq=b_eq,
            bounds=bounds,
            method="highs",
        )
        if not res.success:
            return {
                "lp_f2": None,
                "rounds": rounds,
                "cuts_added": cuts_added,
                "time": time.perf_counter() - t0,
                "status": res.message,
            }
        lp_val = float(res.fun)
        x_bar = res.x[:m_k]

        # Separate violated directed cuts by min-cut from q to each j != q
        new_cuts = 0
        for j in non_root:
            dinic = Dinic(n)
            for k, p in enumerate(kept):
                if x_bar[k] > 1e-10:
                    dinic.add_edge(p.tail, p.head, float(x_bar[k]))
            mf, reachable = dinic.max_flow_min_cut(q, j)
            if mf < 1.0 - 1e-6:
                S = frozenset(v for v in range(n) if not reachable[v])
                if S and S not in seen_cuts:
                    seen_cuts.add(S)
                    # -sum_{p in delta^-(S)} x_p <= -1
                    row = [(k, -1.0) for k, p in enumerate(kept) if p.tail not in S and p.head in S]
                    ub_rows_idx.append(row)
                    b_ub_list.append(-1.0)
                    new_cuts += 1
                    cuts_added += 1

        if new_cuts == 0:
            break

    return {
        "lp_f2": lp_val,
        "rounds": rounds,
        "cuts_added": cuts_added,
        "time": time.perf_counter() - t0,
        "status": "optimal",
    }


def main():
    parser = argparse.ArgumentParser(description="IOAD exact MILP (F1) and directed-cut LP (F2) solver")
    parser.add_argument("instance", type=Path, help="Path to IOAD instance file")
    parser.add_argument("--time", type=float, default=300.0, help="MILP time limit in seconds")
    parser.add_argument("--sol-out", type=Path, default=None, help="Write MILP solution to file")
    parser.add_argument("--json-out", type=Path, default=None, help="Write JSON summary to file")
    parser.add_argument("--f2-lp", action="store_true", help="Also solve (F2) LP relaxation via cutting planes")
    args = parser.parse_args()

    inst = read_instance(args.instance)
    res_f1 = solve_f1_milp(inst, time_limit=args.time)

    if args.sol_out is not None:
        write_solution(
            args.sol_out,
            inst,
            feasible=res_f1["feasible"],
            cost=res_f1["best_cost"] or 0,
            F=res_f1["F"],
            I=res_f1["I"],
        )

    summary = {"instance": str(args.instance), "n": inst.n, "m": inst.m, "B": inst.B, "F1": res_f1}

    if args.f2_lp:
        res_f2 = solve_f2_lp_relaxation(inst)
        summary["F2_LP"] = res_f2

    if args.json_out is not None:
        with args.json_out.open("w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)

    print(
        f"[MILP F1] {args.instance.name}: n={inst.n}, m={inst.m}, B={inst.B} | "
        f"LP(F1)={res_f1['lp_f1']:.2f} | best={res_f1['best_cost']} | "
        f"bound={res_f1['best_bound']} | gap={res_f1['gap']} | time={res_f1['milp_time']:.3f}s"
    )
    if args.f2_lp and "F2_LP" in summary and summary["F2_LP"]["lp_f2"] is not None:
        f2 = summary["F2_LP"]
        diff = f2["lp_f2"] - (res_f1["lp_f1"] or 0.0)
        print(
            f"[LP  F2] {args.instance.name}: LP(F2)={f2['lp_f2']:.2f} "
            f"(+{diff:.2f} over F1) | cuts={f2['cuts_added']} | rounds={f2['rounds']} | time={f2['time']:.3f}s"
        )


if __name__ == "__main__":
    main()
