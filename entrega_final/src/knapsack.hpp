#pragma once

#include "ioad_io.hpp"

#include <algorithm>
#include <cstdint>
#include <numeric>
#include <vector>

namespace ioad {

// Incremental O(log m) evaluator for the prefix-greedy 0-1 knapsack decoder.
//
// All permissions with 0 < b_p <= B are sorted globally once in descending order
// of ratio s_p / b_p (exact cross-multiplication using __int128).
// Permissions with b_p == 0 are always installed (tracked via free_savings).
// Permissions with b_p > B can never be installed in any feasible solution.
//
// Two Fenwick trees (BITs) indexed by the global ratio order store:
//   - bit_b: installation costs b_p of currently active permissions
//   - bit_s: savings s_p of currently active permissions
// Each arc activation/deactivation takes O(log m), and locating the break item
// of the prefix-greedy decoder is a single O(log m) binary lifting descent.
class FenwickPrefixGreedy {
public:
    explicit FenwickPrefixGreedy(const Instance& inst) : inst_(inst), B_(inst.B) {
        std::vector<int> order;
        order.reserve(inst.m);
        for (int p = 0; p < inst.m; ++p) {
            if (inst.perms[p].b > 0 && inst.perms[p].b <= B_) {
                order.push_back(p);
            }
        }

        std::sort(order.begin(), order.end(), [&](int a, int b) {
            const auto& pa = inst.perms[a];
            const auto& pb = inst.perms[b];
            __int128 lhs = static_cast<__int128>(pa.s) * pb.b;
            __int128 rhs = static_cast<__int128>(pb.s) * pa.b;
            if (lhs != rhs) return lhs > rhs;
            if (pa.s != pb.s) return pa.s > pb.s;
            return a < b;
        });

        K_ = static_cast<int>(order.size());
        rank_.assign(inst.m, 0);
        for (int i = 0; i < K_; ++i) {
            rank_[order[i]] = i + 1; // 1-based BIT index
        }

        max_pow2_ = 1;
        while ((max_pow2_ << 1) <= K_) {
            max_pow2_ <<= 1;
        }
        if (K_ == 0) max_pow2_ = 0;

        bit_b_.assign(K_ + 1, 0);
        bit_s_.assign(K_ + 1, 0);
    }

    void reset_from_arborescence(const std::vector<int>& pi) {
        std::fill(bit_b_.begin(), bit_b_.end(), 0);
        std::fill(bit_s_.begin(), bit_s_.end(), 0);
        total_c_ = 0;
        free_savings_ = 0;
        for (int v = 0; v < inst_.n; ++v) {
            if (v == inst_.root) continue;
            activate(pi[v]);
        }
    }

    void activate(int pid) {
        const auto& p = inst_.perms[pid];
        total_c_ += p.c;
        if (p.b == 0) {
            free_savings_ += p.s;
        } else if (int r = rank_[pid]; r > 0) {
            add_bit(r, p.b, p.s);
        }
    }

    void deactivate(int pid) {
        const auto& p = inst_.perms[pid];
        total_c_ -= p.c;
        if (p.b == 0) {
            free_savings_ -= p.s;
        } else if (int r = rank_[pid]; r > 0) {
            add_bit(r, -p.b, -p.s);
        }
    }

    void swap_arc(int old_pid, int new_pid) {
        deactivate(old_pid);
        activate(new_pid);
    }

    // Computes S_gul(pi) in O(log m) via simultaneous binary lifting on bit_b and bit_s.
    int64_t greedy_savings() const {
        int64_t acc_b = 0;
        int64_t acc_s = 0;
        int pos = 0;
        for (int step = max_pow2_; step > 0; step >>= 1) {
            int nxt = pos + step;
            if (nxt <= K_ && acc_b + bit_b_[nxt] <= B_) {
                pos = nxt;
                acc_b += bit_b_[nxt];
                acc_s += bit_s_[nxt];
            }
        }
        return free_savings_ + acc_s;
    }

    // Returns approximate objective \tilde{f}(pi) = sum c_{pi(j)} - S_gul(pi).
    int64_t f_tilde() const {
        return total_c_ - greedy_savings();
    }

    int64_t total_c() const { return total_c_; }
    int rank_of(int pid) const { return rank_[pid]; }

private:
    void add_bit(int idx, int64_t db, int64_t ds) {
        for (int i = idx; i <= K_; i += (i & -i)) {
            bit_b_[i] += db;
            bit_s_[i] += ds;
        }
    }

    const Instance& inst_;
    int64_t B_ = 0;
    int K_ = 0;
    int max_pow2_ = 0;
    std::vector<int> rank_;
    std::vector<int64_t> bit_b_;
    std::vector<int64_t> bit_s_;
    int64_t total_c_ = 0;
    int64_t free_savings_ = 0;
};

// Reference brute-force prefix-greedy evaluator (useful for verification/testing).
inline int64_t eval_prefix_greedy_exact_ref(const Instance& inst, const std::vector<int>& pi) {
    int64_t total_c = 0;
    int64_t savings = 0;
    std::vector<int> items;
    items.reserve(inst.n - 1);

    for (int v = 0; v < inst.n; ++v) {
        if (v == inst.root) continue;
        int pid = pi[v];
        const auto& p = inst.perms[pid];
        total_c += p.c;
        if (p.b == 0) {
            savings += p.s;
        } else if (p.b <= inst.B) {
            items.push_back(pid);
        }
    }

    std::sort(items.begin(), items.end(), [&](int a, int b) {
        const auto& pa = inst.perms[a];
        const auto& pb = inst.perms[b];
        __int128 lhs = static_cast<__int128>(pa.s) * pb.b;
        __int128 rhs = static_cast<__int128>(pb.s) * pa.b;
        if (lhs != rhs) return lhs > rhs;
        if (pa.s != pb.s) return pa.s > pb.s;
        return a < b;
    });

    int64_t used_b = 0;
    for (int pid : items) {
        const auto& p = inst.perms[pid];
        if (used_b + p.b <= inst.B) {
            used_b += p.b;
            savings += p.s;
        } else {
            break; // prefix-greedy stops at the first break item
        }
    }
    return total_c - savings;
}

// Exact 0-1 knapsack DP for evaluating the true cost of an arborescence `pi`.
// Uses O(B) memory (single vector of B + 1 int64_t) by iterating capacities in descending order.
// Reuses caller-provided workspace `dp` to avoid repeated allocations.
inline int64_t solve_exact_cost_dp(
    const Instance& inst,
    const std::vector<int>& pi,
    std::vector<int64_t>& dp) {

    const int64_t B = inst.B;
    int64_t total_c = 0;
    int64_t free_savings = 0;

    std::vector<int> items;
    items.reserve(inst.n - 1);
    int64_t sum_b = 0;

    for (int v = 0; v < inst.n; ++v) {
        if (v == inst.root) continue;
        int pid = pi[v];
        const auto& p = inst.perms[pid];
        total_c += p.c;
        if (p.b == 0) {
            free_savings += p.s;
        } else if (p.b <= B) {
            items.push_back(pid);
            sum_b += p.b;
        }
    }

    // Fast path: all active presses fit within budget B
    if (sum_b <= B) {
        int64_t all_s = free_savings;
        for (int pid : items) all_s += inst.perms[pid].s;
        return total_c - all_s;
    }

    if (static_cast<int64_t>(dp.size()) < B + 1) {
        dp.resize(static_cast<size_t>(B + 1));
    }

    dp[0] = 0;
    int64_t cur_lim = 0;

    for (int pid : items) {
        const int64_t w_item = inst.perms[pid].b;
        const int64_t s_item = inst.perms[pid].s;
        const int64_t new_lim = std::min(B, cur_lim + w_item);

        // Preserve monotonicity of dp over [0, new_lim]
        const int64_t prev_max = dp[static_cast<size_t>(cur_lim)];
        for (int64_t w = cur_lim + 1; w <= new_lim; ++w) {
            dp[static_cast<size_t>(w)] = prev_max;
        }

        for (int64_t w = new_lim; w >= w_item; --w) {
            int64_t cand = dp[static_cast<size_t>(w - w_item)] + s_item;
            if (cand > dp[static_cast<size_t>(w)]) {
                dp[static_cast<size_t>(w)] = cand;
            }
        }
        cur_lim = new_lim;
    }

    int64_t opt_savings = free_savings + dp[static_cast<size_t>(cur_lim)];
    return total_c - opt_savings;
}

// Reconstructs the exact optimal press set I for arborescence `pi` via 0-1 knapsack DP
// using a compact bitset decision table (~(n-1)*(B+1)/8 bytes, <= ~5 MB for n=500, B=81000).
inline Solution build_exact_solution(const Instance& inst, const std::vector<int>& pi) {
    Solution sol;
    sol.feasible = true;
    sol.F.reserve(inst.n - 1);

    const int64_t B = inst.B;
    int64_t total_c = 0;
    int64_t free_savings = 0;

    std::vector<int> items;
    items.reserve(inst.n - 1);
    int64_t sum_b = 0;

    for (int v = 0; v < inst.n; ++v) {
        if (v == inst.root) continue;
        int pid = pi[v];
        sol.F.push_back(pid);
        const auto& p = inst.perms[pid];
        total_c += p.c;
        if (p.b == 0) {
            free_savings += p.s;
            sol.I.push_back(pid);
        } else if (p.b <= B) {
            items.push_back(pid);
            sum_b += p.b;
        }
    }

    std::sort(sol.F.begin(), sol.F.end());

    if (sum_b <= B) {
        int64_t all_s = free_savings;
        for (int pid : items) {
            all_s += inst.perms[pid].s;
            sol.I.push_back(pid);
        }
        std::sort(sol.I.begin(), sol.I.end());
        sol.exact_cost = total_c - all_s;
        return sol;
    }

    const size_t num_items = items.size();
    const size_t cap_size = static_cast<size_t>(B + 1);
    const size_t words_per_row = (cap_size + 63) / 64;

    std::vector<int64_t> dp(cap_size, 0);
    std::vector<uint64_t> take(num_items * words_per_row, 0);

    for (size_t idx = 0; idx < num_items; ++idx) {
        const int pid = items[idx];
        const int64_t w_item = inst.perms[pid].b;
        const int64_t s_item = inst.perms[pid].s;

        uint64_t* row = take.data() + idx * words_per_row;
        for (int64_t w = B; w >= w_item; --w) {
            int64_t cand = dp[static_cast<size_t>(w - w_item)] + s_item;
            if (cand > dp[static_cast<size_t>(w)]) {
                dp[static_cast<size_t>(w)] = cand;
                row[static_cast<size_t>(w) >> 6] |= (uint64_t(1) << (static_cast<size_t>(w) & 63));
            }
        }
    }

    int64_t opt_savings = free_savings + dp[static_cast<size_t>(B)];
    sol.exact_cost = total_c - opt_savings;

    // Backtrack chosen items
    int64_t rem_w = B;
    for (size_t idx = num_items; idx-- > 0;) {
        const uint64_t* row = take.data() + idx * words_per_row;
        if ((row[static_cast<size_t>(rem_w) >> 6] >> (static_cast<size_t>(rem_w) & 63)) & 1ULL) {
            int pid = items[idx];
            sol.I.push_back(pid);
            rem_w -= inst.perms[pid].b;
        }
    }

    std::sort(sol.I.begin(), sol.I.end());
    return sol;
}

} // namespace ioad
