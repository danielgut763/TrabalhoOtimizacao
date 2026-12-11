#include "edmonds.hpp"
#include "ioad_io.hpp"
#include "knapsack.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <random>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace ioad {

struct Config {
    std::string input_path;  // empty => stdin
    std::string output_path; // first positional arg (optional)
    std::string stats_path;  // optional JSON stats output
    uint64_t seed = 42;
    double time_limit = 300.0;
    double r = 0.98;
    int kappa = 50;
    double p_i = 0.90;
    double p_f = 0.02;
    double delta = 0.20;
    int init_mode = 0;       // 0: Chu-Liu/Edmonds on c_p; 1: perturbed c'_p
    int elite_size = 20;     // E
    int exact_period = 1;    // evaluate archive every exact_period levels
    bool reheat = false;     // reference version = false
    int max_reheats = 5;
    int freeze_limit = 5;
    int cal_jumps = 1000;
    bool quiet = false;
};

struct EliteEntry {
    std::vector<int> pi;
    uint64_t hash = 0;
    int64_t f_tilde = 0;
    int64_t exact_cost = 0;
    bool evaluated = false;
};

inline uint64_t hash_pi(const std::vector<int>& pi) {
    uint64_t h = 14695981039346656037ULL; // FNV-1a 64-bit
    for (int x : pi) {
        h ^= static_cast<uint64_t>(x + 1);
        h *= 1099511628211ULL;
    }
    return h;
}

class EliteArchive {
public:
    explicit EliteArchive(int capacity) : cap_(std::max(1, capacity)) {}

    bool empty() const { return entries_.empty(); }
    int size() const { return static_cast<int>(entries_.size()); }
    int capacity() const { return cap_; }

    int64_t worst_f_tilde() const {
        if (entries_.empty()) return std::numeric_limits<int64_t>::max();
        return entries_[worst_idx_].f_tilde;
    }

    // Attempts to insert arborescence `pi` with approximate cost `f_tilde`.
    // Rejects duplicates (by parent vector) and entries not improving the worst when full.
    bool try_insert(const std::vector<int>& pi, int64_t f_tilde) {
        if (static_cast<int>(entries_.size()) >= cap_ && f_tilde >= entries_[worst_idx_].f_tilde) {
            return false;
        }
        uint64_t h = hash_pi(pi);
        for (const auto& e : entries_) {
            if (e.hash == h && e.pi == pi) {
                return false; // duplicate
            }
        }

        EliteEntry ne;
        ne.pi = pi;
        ne.hash = h;
        ne.f_tilde = f_tilde;
        ne.exact_cost = 0;
        ne.evaluated = false;

        if (static_cast<int>(entries_.size()) < cap_) {
            entries_.push_back(std::move(ne));
        } else {
            entries_[worst_idx_] = std::move(ne);
        }
        recompute_worst();
        return true;
    }

    // Evaluates all unevaluated entries via exact DP and returns how many were evaluated.
    int evaluate_pending(
        const Instance& inst,
        std::vector<int64_t>& dp_buf,
        int64_t& best_exact_cost,
        std::vector<int>& best_exact_pi,
        bool& incumbent_improved) {

        int count = 0;
        for (auto& e : entries_) {
            if (!e.evaluated) {
                e.exact_cost = solve_exact_cost_dp(inst, e.pi, dp_buf);
                e.evaluated = true;
                ++count;
                if (e.exact_cost < best_exact_cost) {
                    best_exact_cost = e.exact_cost;
                    best_exact_pi = e.pi;
                    incumbent_improved = true;
                }
            }
        }
        return count;
    }

    const std::vector<EliteEntry>& entries() const { return entries_; }

private:
    void recompute_worst() {
        worst_idx_ = 0;
        for (size_t i = 1; i < entries_.size(); ++i) {
            if (entries_[i].f_tilde > entries_[worst_idx_].f_tilde) {
                worst_idx_ = i;
            }
        }
    }

    int cap_ = 20;
    size_t worst_idx_ = 0;
    std::vector<EliteEntry> entries_;
};

// Returns true iff `target` is an ancestor of `node` (or equal to `node`) in arborescence `pi`.
// Used to test whether replacing pi[target] by an arc (node -> target) creates a cycle.
inline bool creates_cycle(const Instance& inst, const std::vector<int>& pi, int target, int tail_node) {
    int cur = tail_node;
    while (cur != inst.root) {
        if (cur == target) return true;
        cur = inst.perms[pi[cur]].tail;
    }
    return false;
}

struct RunStats {
    bool feasible = false;
    int64_t init_f_tilde = 0;
    int64_t init_exact_cost = 0;
    int64_t best_f_tilde = 0;
    int64_t best_exact_cost = 0;
    double T0 = 0.0;
    double T_final = 0.0;
    double time_to_best = 0.0;
    double total_time = 0.0;
    int temp_levels = 0;
    int reheats_used = 0;
    uint64_t total_jumps = 0;
    uint64_t accepted_jumps = 0;
    uint64_t dp_evaluations = 0;
    std::string stop_reason;

    // Discrepancy between \tilde{f} and exact cost in the final elite archive
    int archive_evaluated = 0;
    int best_exact_rank_in_f_tilde = 0;
    int64_t best_f_tilde_exact_cost = 0;
    int64_t max_approx_error = 0;
    double avg_approx_error = 0.0;
    int rank_inversions = 0;
    double kendall_tau = 1.0;

    // Convergence log: (elapsed_sec, best_exact_cost, best_f_tilde, T)
    struct Point {
        double t;
        int64_t exact_cost;
        int64_t f_tilde;
        double T;
    };
    std::vector<Point> history;
};

// Calibrates initial temperature T0 targeting worsening acceptance probability p_i
// using short 1-level probes of `cal_jumps` iterations, starting from
// T = -mean(Delta^+) / ln(p_i), bracketing by doubling/halving, then bisecting
// until |rate - p_i| <= 0.02 or 20 adjustments.
double calibrate_initial_temperature(
    const Instance& inst,
    const std::vector<int>& init_pi,
    const std::vector<int>& non_root,
    const Config& cfg) {

    const int n_minus_1 = static_cast<int>(non_root.size());
    if (n_minus_1 <= 0) return 1.0;

    FenwickPrefixGreedy eval(inst);
    std::uniform_int_distribution<int> pick_node(0, n_minus_1 - 1);
    std::uniform_real_distribution<double> u01(0.0, 1.0);

    // Phase 1: collect sample of worsening deltas to form initial estimate -mean(Delta^+) / ln(p_i)
    std::vector<int> pi = init_pi;
    eval.reset_from_arborescence(pi);
    int64_t cur_f = eval.f_tilde();

    std::mt19937_64 sample_rng(cfg.seed ^ 0x9E3779B97F4A7C15ULL);
    double sum_pos_delta = 0.0;
    int count_pos_delta = 0;

    for (int it = 0; it < cfg.cal_jumps; ++it) {
        int j = non_root[pick_node(sample_rng)];
        const auto& inc = inst.in_arcs[j];
        if (inc.empty()) continue;
        std::uniform_int_distribution<int> pick_arc(0, static_cast<int>(inc.size()) - 1);
        int cand_p = inc[pick_arc(sample_rng)];
        int old_p = pi[j];
        if (cand_p == old_p) continue;
        if (creates_cycle(inst, pi, j, inst.perms[cand_p].tail)) continue;

        eval.swap_arc(old_p, cand_p);
        int64_t new_f = eval.f_tilde();
        int64_t delta = new_f - cur_f;
        if (delta > 0) {
            sum_pos_delta += static_cast<double>(delta);
            ++count_pos_delta;
        }
        // Revert so we sample neighborhood around initial state (or walk gently);
        // accepting improving moves lets us probe around the local basin.
        if (delta <= 0) {
            pi[j] = cand_p;
            cur_f = new_f;
        } else {
            eval.swap_arc(cand_p, old_p);
        }
    }

    double T = 1.0;
    if (count_pos_delta > 0 && cfg.p_i > 0.0 && cfg.p_i < 1.0) {
        double mean_pos = sum_pos_delta / static_cast<double>(count_pos_delta);
        T = -mean_pos / std::log(cfg.p_i);
        if (!(T > 0.0) || !std::isfinite(T)) T = 1.0;
    }

    // Helper: run a quick 1-level SA probe of I_cal jumps at temperature temp
    auto measure_acceptance = [&](double temp, uint64_t probe_seed) -> double {
        std::vector<int> p_vec = init_pi;
        eval.reset_from_arborescence(p_vec);
        int64_t f_cur = eval.f_tilde();
        std::mt19937_64 rng(probe_seed);

        int proposed_worse = 0;
        int accepted_worse = 0;

        for (int it = 0; it < cfg.cal_jumps; ++it) {
            int j = non_root[pick_node(rng)];
            const auto& inc = inst.in_arcs[j];
            if (inc.empty()) continue;
            std::uniform_int_distribution<int> pick_arc(0, static_cast<int>(inc.size()) - 1);
            int cand_p = inc[pick_arc(rng)];
            int old_p = p_vec[j];
            if (cand_p == old_p) continue;
            if (creates_cycle(inst, p_vec, j, inst.perms[cand_p].tail)) continue;

            eval.swap_arc(old_p, cand_p);
            int64_t f_new = eval.f_tilde();
            int64_t delta = f_new - f_cur;

            bool accept = false;
            if (delta <= 0) {
                accept = true;
            } else {
                ++proposed_worse;
                double prob = std::exp(-static_cast<double>(delta) / temp);
                if (u01(rng) < prob) {
                    accept = true;
                    ++accepted_worse;
                }
            }

            if (accept) {
                p_vec[j] = cand_p;
                f_cur = f_new;
            } else {
                eval.swap_arc(cand_p, old_p);
            }
        }

        if (proposed_worse == 0) return 1.0;
        return static_cast<double>(accepted_worse) / static_cast<double>(proposed_worse);
    };

    const uint64_t probe_seed = cfg.seed ^ 0xBF58476D1CE4E5B9ULL;
    double rate = measure_acceptance(T, probe_seed);
    double best_T = T;
    double best_err = std::fabs(rate - cfg.p_i);

    bool has_low = false, has_high = false;
    double T_low = 0.0, T_high = 0.0;
    if (rate < cfg.p_i) {
        has_low = true;
        T_low = T;
    } else if (rate > cfg.p_i) {
        has_high = true;
        T_high = T;
    }

    for (int step = 0; step < 20 && best_err > 0.02; ++step) {
        if (!has_low || !has_high) {
            if (rate < cfg.p_i) {
                T *= 2.0;
                if (T > 1e15) break;
            } else {
                T *= 0.5;
                if (T < 1e-9) break;
            }
        } else {
            T = 0.5 * (T_low + T_high);
        }

        rate = measure_acceptance(T, probe_seed);
        double err = std::fabs(rate - cfg.p_i);
        if (err < best_err) {
            best_err = err;
            best_T = T;
        }
        if (rate < cfg.p_i) {
            has_low = true;
            T_low = T;
        } else if (rate > cfg.p_i) {
            has_high = true;
            T_high = T;
        }
    }

    return std::max(best_T, 1e-6);
}

Solution run_simulated_annealing(const Instance& inst, const Config& cfg, RunStats& stats) {
    using Clock = std::chrono::steady_clock;
    auto t_start = Clock::now();
    auto elapsed_sec = [&]() -> double {
        return std::chrono::duration<double>(Clock::now() - t_start).count();
    };

    // 1. Reachability check via BFS from root q
    if (!check_reachability(inst)) {
        stats.feasible = false;
        stats.stop_reason = "infeasible";
        stats.total_time = elapsed_sec();
        return Solution{};
    }

    // Trivial case: n == 1
    if (inst.n == 1) {
        stats.feasible = true;
        stats.stop_reason = "trivial";
        stats.total_time = elapsed_sec();
        Solution sol;
        sol.feasible = true;
        sol.exact_cost = 0;
        return sol;
    }

    std::mt19937_64 rng(cfg.seed);

    // 2. Initial solution: Chu-Liu/Edmonds (standard or perturbed)
    std::vector<int64_t> init_weights(inst.m);
    if (cfg.init_mode == 0) {
        for (int p = 0; p < inst.m; ++p) {
            init_weights[p] = inst.perms[p].c;
        }
    } else {
        std::uniform_real_distribution<double> eps_dist(-cfg.delta, cfg.delta);
        for (int p = 0; p < inst.m; ++p) {
            double perturbed = static_cast<double>(inst.perms[p].c) * (1.0 + eps_dist(rng));
            init_weights[p] = static_cast<int64_t>(std::ceil(perturbed));
            if (init_weights[p] < 0) init_weights[p] = 0;
        }
    }

    std::vector<int> pi = chu_liu_edmonds(inst, init_weights);
    if (pi.empty()) {
        stats.feasible = false;
        stats.stop_reason = "infeasible";
        stats.total_time = elapsed_sec();
        return Solution{};
    }

    stats.feasible = true;

    std::vector<int> non_root;
    non_root.reserve(inst.n - 1);
    for (int v = 0; v < inst.n; ++v) {
        if (v != inst.root) non_root.push_back(v);
    }

    FenwickPrefixGreedy eval(inst);
    eval.reset_from_arborescence(pi);
    int64_t cur_f = eval.f_tilde();

    std::vector<int64_t> dp_buf;
    int64_t init_exact = solve_exact_cost_dp(inst, pi, dp_buf);
    stats.dp_evaluations += 1;

    stats.init_f_tilde = cur_f;
    stats.init_exact_cost = init_exact;

    int64_t best_f_tilde = cur_f;
    int64_t best_exact_cost = init_exact;
    std::vector<int> best_exact_pi = pi;
    stats.time_to_best = elapsed_sec();

    EliteArchive archive(cfg.elite_size);
    archive.try_insert(pi, cur_f);
    // Mark initial entry evaluated immediately
    {
        bool dummy = false;
        archive.evaluate_pending(inst, dp_buf, best_exact_cost, best_exact_pi, dummy);
        stats.dp_evaluations += 1;
    }

    // 3. Initial temperature calibration
    double T0 = calibrate_initial_temperature(inst, pi, non_root, cfg);
    double T = T0;
    stats.T0 = T0;

    stats.history.push_back({elapsed_sec(), best_exact_cost, best_f_tilde, T});

    // 4. Main Simulated Annealing loop (two nested loops, Algorithm 10.6)
    const int n_minus_1 = static_cast<int>(non_root.size());
    const int jumps_per_level = std::max(1, cfg.kappa * n_minus_1);
    std::uniform_int_distribution<int> pick_node(0, n_minus_1 - 1);
    std::uniform_real_distribution<double> u01(0.0, 1.0);

    int freeze_counter = 0;
    int reheats_used = 0;
    int level = 0;
    bool time_expired = false;

    while (elapsed_sec() < cfg.time_limit) {
        ++level;
        int accepted_in_level = 0;
        bool improved_this_level = false;

        for (int it = 0; it < jumps_per_level; ++it) {
            if ((it & 1023) == 0 && elapsed_sec() >= cfg.time_limit) {
                time_expired = true;
                break;
            }

            ++stats.total_jumps;

            // Symmetric proposal: pick j != q uniformly, then pick incoming arc uniformly
            int j = non_root[pick_node(rng)];
            const auto& inc = inst.in_arcs[j];
            if (inc.empty()) continue;

            std::uniform_int_distribution<int> pick_arc(0, static_cast<int>(inc.size()) - 1);
            int cand_p = inc[pick_arc(rng)];
            int old_p = pi[j];

            // Self-move or cycle => counted as jump without movement (no renormalization)
            if (cand_p == old_p) continue;
            if (creates_cycle(inst, pi, j, inst.perms[cand_p].tail)) continue;

            // Incremental O(log m) evaluation via dual Fenwick trees
            eval.swap_arc(old_p, cand_p);
            int64_t new_f = eval.f_tilde();
            int64_t delta = new_f - cur_f;

            bool accept = false;
            if (delta <= 0) {
                accept = true;
            } else {
                double prob = std::exp(-static_cast<double>(delta) / T);
                if (u01(rng) < prob) {
                    accept = true;
                }
            }

            if (accept) {
                pi[j] = cand_p;
                cur_f = new_f;
                ++accepted_in_level;
                ++stats.accepted_jumps;

                if (cur_f < best_f_tilde) {
                    best_f_tilde = cur_f;
                    improved_this_level = true;
                }

                // Elite archive insertion
                if (archive.size() < archive.capacity() || cur_f < archive.worst_f_tilde()) {
                    archive.try_insert(pi, cur_f);
                }
            } else {
                // Revert Fenwick tree update
                eval.swap_arc(cand_p, old_p);
            }
        }

        // Exact DP evaluation of pending elite archive entries
        if (level % std::max(1, cfg.exact_period) == 0 || time_expired) {
            bool inc_imp = false;
            int evaluated_now = archive.evaluate_pending(
                inst, dp_buf, best_exact_cost, best_exact_pi, inc_imp);
            stats.dp_evaluations += static_cast<uint64_t>(evaluated_now);
            if (inc_imp) {
                stats.time_to_best = elapsed_sec();
                improved_this_level = true;
                stats.history.push_back({stats.time_to_best, best_exact_cost, best_f_tilde, T});
            }
        }

        if (time_expired) {
            stats.stop_reason = "time_limit";
            break;
        }

        // Acceptance-rate freezing criterion
        double acc_rate = static_cast<double>(accepted_in_level) / static_cast<double>(jumps_per_level);
        if (improved_this_level) {
            freeze_counter = 0;
        } else if (acc_rate < cfg.p_f) {
            ++freeze_counter;
        }

        // Geometric cooling
        T *= cfg.r;
        stats.T_final = T;

        if (level % 20 == 0) {
            stats.history.push_back({elapsed_sec(), best_exact_cost, best_f_tilde, T});
        }

        if (freeze_counter >= cfg.freeze_limit) {
            if (cfg.reheat && reheats_used < cfg.max_reheats) {
                ++reheats_used;
                pi = best_exact_pi;
                eval.reset_from_arborescence(pi);
                cur_f = eval.f_tilde();
                T = 0.5 * T0;
                freeze_counter = 0;
                stats.history.push_back({elapsed_sec(), best_exact_cost, best_f_tilde, T});
            } else {
                stats.stop_reason = cfg.reheat ? "frozen_after_reheats" : "frozen";
                break;
            }
        }
    }

    // Final sweep of any remaining unevaluated archive entries
    {
        bool inc_imp = false;
        int evaluated_now = archive.evaluate_pending(
            inst, dp_buf, best_exact_cost, best_exact_pi, inc_imp);
        stats.dp_evaluations += static_cast<uint64_t>(evaluated_now);
        if (inc_imp) {
            stats.time_to_best = elapsed_sec();
        }
    }

    if (stats.stop_reason.empty()) {
        stats.stop_reason = "time_limit";
    }
    stats.temp_levels = level;
    stats.reheats_used = reheats_used;
    stats.best_f_tilde = best_f_tilde;
    stats.best_exact_cost = best_exact_cost;
    stats.total_time = elapsed_sec();
    stats.history.push_back({stats.total_time, best_exact_cost, best_f_tilde, T});

    // Compute ranking discrepancy between \tilde{f} and exact cost over elite archive
    {
        std::vector<EliteEntry> sorted_entries;
        for (const auto& e : archive.entries()) {
            if (e.evaluated) sorted_entries.push_back(e);
        }
        std::sort(sorted_entries.begin(), sorted_entries.end(),
                  [](const EliteEntry& a, const EliteEntry& b) {
                      if (a.f_tilde != b.f_tilde) return a.f_tilde < b.f_tilde;
                      return a.exact_cost < b.exact_cost;
                  });
        stats.archive_evaluated = static_cast<int>(sorted_entries.size());
        if (!sorted_entries.empty()) {
            stats.best_f_tilde_exact_cost = sorted_entries[0].exact_cost;
            int64_t min_ex = std::numeric_limits<int64_t>::max();
            int best_rank = 1;
            int64_t max_err = 0;
            double sum_err = 0.0;
            for (size_t i = 0; i < sorted_entries.size(); ++i) {
                int64_t err = sorted_entries[i].f_tilde - sorted_entries[i].exact_cost;
                if (err > max_err) max_err = err;
                sum_err += static_cast<double>(err);
                if (sorted_entries[i].exact_cost < min_ex) {
                    min_ex = sorted_entries[i].exact_cost;
                    best_rank = static_cast<int>(i) + 1;
                }
            }
            stats.best_exact_rank_in_f_tilde = best_rank;
            stats.max_approx_error = max_err;
            stats.avg_approx_error = sum_err / static_cast<double>(sorted_entries.size());

            int inversions = 0;
            int concordant = 0;
            int total_pairs = 0;
            for (size_t i = 0; i < sorted_entries.size(); ++i) {
                for (size_t j = i + 1; j < sorted_entries.size(); ++j) {
                    if (sorted_entries[i].f_tilde == sorted_entries[j].f_tilde) continue;
                    if (sorted_entries[i].exact_cost == sorted_entries[j].exact_cost) continue;
                    ++total_pairs;
                    if (sorted_entries[i].exact_cost > sorted_entries[j].exact_cost) {
                        ++inversions;
                    } else {
                        ++concordant;
                    }
                }
            }
            stats.rank_inversions = inversions;
            stats.kendall_tau = (total_pairs > 0)
                                    ? static_cast<double>(concordant - inversions) / static_cast<double>(total_pairs)
                                    : 1.0;
        }
    }

    // Reconstruct exact optimal press set I for the final incumbent arborescence
    Solution final_sol = build_exact_solution(inst, best_exact_pi);
    return final_sol;
}

void write_stats_json(const std::string& path, const Config& cfg, const RunStats& st) {
    std::ofstream out(path);
    if (!out) {
        throw std::runtime_error("Cannot open stats file for writing: " + path);
    }
    out << std::fixed << std::setprecision(6);
    out << "{\n";
    out << "  \"feasible\": " << (st.feasible ? "true" : "false") << ",\n";
    out << "  \"seed\": " << cfg.seed << ",\n";
    out << "  \"r\": " << cfg.r << ",\n";
    out << "  \"kappa\": " << cfg.kappa << ",\n";
    out << "  \"pi\": " << cfg.p_i << ",\n";
    out << "  \"pf\": " << cfg.p_f << ",\n";
    out << "  \"delta\": " << cfg.delta << ",\n";
    out << "  \"init_mode\": " << cfg.init_mode << ",\n";
    out << "  \"elite_size\": " << cfg.elite_size << ",\n";
    out << "  \"exact_period\": " << cfg.exact_period << ",\n";
    out << "  \"reheat\": " << (cfg.reheat ? "true" : "false") << ",\n";
    out << "  \"init_f_tilde\": " << st.init_f_tilde << ",\n";
    out << "  \"init_exact_cost\": " << st.init_exact_cost << ",\n";
    out << "  \"best_f_tilde\": " << st.best_f_tilde << ",\n";
    out << "  \"best_exact_cost\": " << st.best_exact_cost << ",\n";
    out << "  \"T0\": " << st.T0 << ",\n";
    out << "  \"T_final\": " << st.T_final << ",\n";
    out << "  \"time_to_best\": " << st.time_to_best << ",\n";
    out << "  \"total_time\": " << st.total_time << ",\n";
    out << "  \"temp_levels\": " << st.temp_levels << ",\n";
    out << "  \"reheats_used\": " << st.reheats_used << ",\n";
    out << "  \"total_jumps\": " << st.total_jumps << ",\n";
    out << "  \"accepted_jumps\": " << st.accepted_jumps << ",\n";
    out << "  \"dp_evaluations\": " << st.dp_evaluations << ",\n";
    out << "  \"stop_reason\": \"" << st.stop_reason << "\",\n";
    out << "  \"discrepancy\": {\n";
    out << "    \"archive_evaluated\": " << st.archive_evaluated << ",\n";
    out << "    \"best_exact_rank_in_f_tilde\": " << st.best_exact_rank_in_f_tilde << ",\n";
    out << "    \"best_f_tilde_exact_cost\": " << st.best_f_tilde_exact_cost << ",\n";
    out << "    \"max_approx_error\": " << st.max_approx_error << ",\n";
    out << "    \"avg_approx_error\": " << st.avg_approx_error << ",\n";
    out << "    \"rank_inversions\": " << st.rank_inversions << ",\n";
    out << "    \"kendall_tau\": " << st.kendall_tau << "\n";
    out << "  },\n";
    out << "  \"history\": [\n";
    for (size_t i = 0; i < st.history.size(); ++i) {
        const auto& pt = st.history[i];
        out << "    {\"t\": " << pt.t << ", \"exact_cost\": " << pt.exact_cost
            << ", \"f_tilde\": " << pt.f_tilde << ", \"T\": " << pt.T << "}"
            << (i + 1 < st.history.size() ? "," : "") << "\n";
    }
    out << "  ]\n";
    out << "}\n";
}

void print_usage(const char* prog) {
    std::cerr
        << "Usage: " << prog << " [output_file] [options] < instance.txt\n"
        << "Options:\n"
        << "  --input <path>        Read instance from file instead of stdin\n"
        << "  --seed <uint64>       Random seed (default: 42)\n"
        << "  --time <double>       Time limit in seconds (default: 300.0)\n"
        << "  --r <double>          Geometric cooling factor (default: 0.98)\n"
        << "  --kappa <int>         Jumps-per-level multiplier kappa, I = kappa*(n-1) (default: 50)\n"
        << "  --pi <double>         Initial acceptance target p_i (default: 0.90)\n"
        << "  --pf <double>         Freezing acceptance threshold p_f (default: 0.02)\n"
        << "  --delta <double>      Perturbation range delta for init_mode=1 (default: 0.20)\n"
        << "  --init <0|1>          0=Chu-Liu/Edmonds on c_p, 1=perturbed (default: 0)\n"
        << "  --elite <int>         Elite archive size E (default: 20)\n"
        << "  --exact-period <int>  Exact DP period in temperature levels (default: 1)\n"
        << "  --reheat <0|1>        Enable reheating variant (default: 0)\n"
        << "  --max-reheats <int>   Maximum number of reheats (default: 5)\n"
        << "  --stats <path>        Write detailed JSON statistics to file\n"
        << "  --quiet               Suppress diagnostic summary on stderr\n"
        << "  --help                Show this help message\n";
}

Config parse_args(int argc, char** argv) {
    Config cfg;
    int i = 1;
    // First positional argument (if not starting with '-') is the output file
    if (i < argc && argv[i][0] != '-') {
        cfg.output_path = argv[i];
        ++i;
    }

    auto require_val = [&](const std::string& opt) -> std::string {
        if (i + 1 >= argc) {
            throw std::runtime_error("Missing value for option: " + opt);
        }
        return argv[++i];
    };

    for (; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--help" || arg == "-h") {
            print_usage(argv[0]);
            std::exit(0);
        } else if (arg == "--input") {
            cfg.input_path = require_val(arg);
        } else if (arg == "--seed") {
            cfg.seed = std::stoull(require_val(arg));
        } else if (arg == "--time") {
            cfg.time_limit = std::stod(require_val(arg));
        } else if (arg == "--r") {
            cfg.r = std::stod(require_val(arg));
        } else if (arg == "--kappa") {
            cfg.kappa = std::stoi(require_val(arg));
        } else if (arg == "--pi") {
            cfg.p_i = std::stod(require_val(arg));
        } else if (arg == "--pf") {
            cfg.p_f = std::stod(require_val(arg));
        } else if (arg == "--delta") {
            cfg.delta = std::stod(require_val(arg));
        } else if (arg == "--init") {
            cfg.init_mode = std::stoi(require_val(arg));
        } else if (arg == "--elite") {
            cfg.elite_size = std::stoi(require_val(arg));
        } else if (arg == "--exact-period") {
            cfg.exact_period = std::stoi(require_val(arg));
        } else if (arg == "--reheat") {
            cfg.reheat = (std::stoi(require_val(arg)) != 0);
        } else if (arg == "--max-reheats") {
            cfg.max_reheats = std::stoi(require_val(arg));
        } else if (arg == "--stats") {
            cfg.stats_path = require_val(arg);
        } else if (arg == "--quiet") {
            cfg.quiet = true;
        } else {
            throw std::runtime_error("Unknown argument: " + arg);
        }
    }

    if (cfg.r <= 0.0 || cfg.r >= 1.0) {
        throw std::runtime_error("Invalid cooling factor r: must be in (0, 1).");
    }
    if (cfg.kappa <= 0) {
        throw std::runtime_error("Invalid kappa: must be > 0.");
    }
    if (cfg.delta < 0.0 || cfg.delta >= 1.0) {
        throw std::runtime_error("Invalid delta: must be in [0, 1).");
    }
    return cfg;
}

} // namespace ioad

int main(int argc, char** argv) {
    try {
        ioad::Config cfg = ioad::parse_args(argc, argv);

        ioad::Instance inst;
        if (!cfg.input_path.empty()) {
            std::ifstream fin(cfg.input_path);
            if (!fin) {
                throw std::runtime_error("Cannot open input file: " + cfg.input_path);
            }
            inst = ioad::read_instance(fin);
        } else {
            inst = ioad::read_instance(std::cin);
        }

        ioad::RunStats stats;
        ioad::Solution sol = ioad::run_simulated_annealing(inst, cfg, stats);

        // Print best solution to stdout
        ioad::write_solution(std::cout, inst, sol);

        // Also write to output file if specified as first CLI argument
        if (!cfg.output_path.empty() && cfg.output_path != "-") {
            std::ofstream fout(cfg.output_path);
            if (!fout) {
                throw std::runtime_error("Cannot open output file: " + cfg.output_path);
            }
            ioad::write_solution(fout, inst, sol);
        }

        if (!cfg.stats_path.empty()) {
            ioad::write_stats_json(cfg.stats_path, cfg, stats);
        }

        if (!cfg.quiet) {
            std::cerr << std::fixed << std::setprecision(4)
                      << "[SA-IOAD] feasible=" << (stats.feasible ? "yes" : "no")
                      << " init_exact=" << stats.init_exact_cost
                      << " best_exact=" << stats.best_exact_cost
                      << " best_f_tilde=" << stats.best_f_tilde
                      << " T0=" << stats.T0
                      << " levels=" << stats.temp_levels
                      << " reheats=" << stats.reheats_used
                      << " dp_evals=" << stats.dp_evaluations
                      << " t_best=" << stats.time_to_best << "s"
                      << " t_total=" << stats.total_time << "s"
                      << " stop=" << stats.stop_reason
                      << " tau=" << stats.kendall_tau
                      << " rank_best_in_ft=" << stats.best_exact_rank_in_f_tilde
                      << "\n";
        }

        return 0;
    } catch (const std::exception& ex) {
        std::cerr << "Error: " << ex.what() << "\n";
        return 1;
    }
}
