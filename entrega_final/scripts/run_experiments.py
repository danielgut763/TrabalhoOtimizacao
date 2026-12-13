#!/usr/bin/env python3
"""
Automated experiment & validation runner for IOAD:
  - Runs MILP (F1) and optional LP (F2) on instances
  - Runs Simulated Annealing (reference without reheat AND reheating variant)
    across multiple replicas/seeds
  - Verifies EVERY solution (both MILP and SA) with the independent C++ verifier
  - Summarizes: initial cost, best, mean, std, gap vs BKV, time-to-best, total time,
    and elite-archive discrepancy (rank of best exact in f_tilde, Kendall tau).
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import subprocess
import sys
from pathlib import Path
from typing import Dict, List


def run_cmd(cmd: List[str], stdin_path: Path | None = None) -> subprocess.CompletedProcess:
    if stdin_path is not None:
        with stdin_path.open("r", encoding="utf-8") as fin:
            return subprocess.run(cmd, stdin=fin, capture_output=True, text=True, check=True)
    return subprocess.run(cmd, capture_output=True, text=True, check=True)


def verify_solution(verifier: Path, inst_path: Path, sol_path: Path) -> str:
    res = subprocess.run([str(verifier), str(inst_path), str(sol_path)], capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Verifier FAILED on {inst_path} / {sol_path}:\n{res.stderr}\n{res.stdout}")
    return res.stdout.strip()


def main():
    parser = argparse.ArgumentParser(description="Run IOAD experimental evaluation pipeline")
    parser.add_argument("--instances-dir", type=Path, default=Path("instances_synth"))
    parser.add_argument("--sa-bin", type=Path, default=Path("build/sa_ioad.exe"))
    parser.add_argument("--verifier-bin", type=Path, default=Path("build/verifier.exe"))
    parser.add_argument("--out-dir", type=Path, default=Path("results"))
    parser.add_argument("--replicas", type=int, default=5)
    parser.add_argument("--sa-time", type=float, default=15.0)
    parser.add_argument("--milp-time", type=float, default=30.0)
    parser.add_argument("--r", type=float, default=0.98)
    parser.add_argument("--kappa", type=int, default=50)
    parser.add_argument("--pf", type=float, default=0.02)
    parser.add_argument("--f2-max-n", type=int, default=40, help="Run F2 LP comparison for instances with n <= this")
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    inst_files = sorted(args.instances_dir.glob("*.txt"))
    if not inst_files:
        print(f"No .txt instances found in {args.instances_dir}", file=sys.stderr)
        sys.exit(1)

    rows: List[Dict] = []

    for inst_path in inst_files:
        name = inst_path.stem
        # Peek header to get n
        n_val = 0
        with inst_path.open("r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if s and not s.startswith("#"):
                    n_val = int(s.split()[0])
                    break

        print(f"\n=== Instance: {name} (n={n_val}) ===")

        # 1. Run MILP (F1) (+ F2 LP if n <= f2_max_n)
        milp_sol_path = args.out_dir / f"{name}_milp.sol"
        milp_json_path = args.out_dir / f"{name}_milp.json"
        milp_cmd = [
            sys.executable,
            "scripts/solve_milp.py",
            str(inst_path),
            "--time",
            str(args.milp_time),
            "--sol-out",
            str(milp_sol_path),
            "--json-out",
            str(milp_json_path),
        ]
        if n_val <= args.f2_max_n:
            milp_cmd.append("--f2-lp")
        res_m = run_cmd(milp_cmd)
        print(res_m.stdout.strip())
        with milp_json_path.open("r", encoding="utf-8") as f:
            milp_data = json.load(f)

        milp_cost = milp_data["F1"]["best_cost"]
        milp_bound = milp_data["F1"]["best_bound"]
        milp_gap = milp_data["F1"]["gap"]
        lp_f1 = milp_data["F1"]["lp_f1"]
        lp_f2 = milp_data.get("F2_LP", {}).get("lp_f2")
        if milp_data["F1"]["feasible"]:
            v_msg = verify_solution(args.verifier_bin, inst_path, milp_sol_path)
            print(f"  [Verify MILP] {v_msg}")

        # 2. Run SA Reference (reheat=0) and SA Reheat (reheat=1)
        for variant, reheat_flag in [("SA_ref", 0), ("SA_reheat", 1)]:
            costs = []
            init_costs = []
            t_bests = []
            t_totals = []
            taus = []
            rank_discrepancies = 0

            for rep in range(args.replicas):
                seed = 1000 + rep * 17
                init_mode = 0 if rep == 0 else 1  # replica 0 exact CLE, others perturbed CLE
                sol_path = args.out_dir / f"{name}_{variant}_rep{rep}.sol"
                stats_path = args.out_dir / f"{name}_{variant}_rep{rep}.json"

                sa_cmd = [
                    str(args.sa_bin),
                    str(sol_path),
                    "--seed", str(seed),
                    "--time", str(args.sa_time),
                    "--r", str(args.r),
                    "--kappa", str(args.kappa),
                    "--pf", str(args.pf),
                    "--init", str(init_mode),
                    "--reheat", str(reheat_flag),
                    "--stats", str(stats_path),
                    "--quiet",
                ]
                run_cmd(sa_cmd, stdin_path=inst_path)
                verify_solution(args.verifier_bin, inst_path, sol_path)

                with stats_path.open("r", encoding="utf-8") as f:
                    st = json.load(f)
                costs.append(st["best_exact_cost"])
                init_costs.append(st["init_exact_cost"])
                t_bests.append(st["time_to_best"])
                t_totals.append(st["total_time"])
                taus.append(st["discrepancy"]["kendall_tau"])
                if st["discrepancy"]["best_exact_rank_in_f_tilde"] > 1:
                    rank_discrepancies += 1

            best_sa = min(costs)
            bkv = min(x for x in [best_sa, milp_cost] if x is not None)
            mean_c = statistics.mean(costs)
            std_c = statistics.stdev(costs) if len(costs) > 1 else 0.0
            gap_bkv_pct = 100.0 * (best_sa - bkv) / bkv if bkv > 0 else 0.0
            mean_gap_bkv_pct = 100.0 * (mean_c - bkv) / bkv if bkv > 0 else 0.0

            print(
                f"  [{variant:9s}] init={init_costs[0]} | best={best_sa} | mean={mean_c:.1f} +- {std_c:.1f} | "
                f"dev_BKV={gap_bkv_pct:.3f}% | t_best={statistics.mean(t_bests):.3f}s | "
                f"t_tot={statistics.mean(t_totals):.3f}s | tau={statistics.mean(taus):.3f} | "
                f"rank_disc={rank_discrepancies}/{args.replicas}"
            )

            rows.append({
                "instance": name,
                "n": n_val,
                "variant": variant,
                "init_exact_rep0": init_costs[0],
                "best_cost": best_sa,
                "mean_cost": round(mean_c, 2),
                "std_cost": round(std_c, 2),
                "bkv": bkv,
                "dev_best_bkv_pct": round(gap_bkv_pct, 4),
                "dev_mean_bkv_pct": round(mean_gap_bkv_pct, 4),
                "mean_time_to_best_s": round(statistics.mean(t_bests), 4),
                "mean_total_time_s": round(statistics.mean(t_totals), 4),
                "mean_kendall_tau": round(statistics.mean(taus), 4),
                "rank_discrepancy_runs": rank_discrepancies,
                "milp_best": milp_cost,
                "milp_bound": round(milp_bound, 2) if milp_bound is not None else None,
                "milp_gap": round(milp_gap, 5) if milp_gap is not None else None,
                "lp_f1": round(lp_f1, 2) if lp_f1 is not None else None,
                "lp_f2": round(lp_f2, 2) if lp_f2 is not None else None,
            })

    csv_path = args.out_dir / "summary.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nSaved summary table to {csv_path}")


if __name__ == "__main__":
    main()
