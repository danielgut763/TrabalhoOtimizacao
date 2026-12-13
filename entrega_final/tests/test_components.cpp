#include "../src/edmonds.hpp"
#include "../src/ioad_io.hpp"
#include "../src/knapsack.hpp"

#include <cassert>
#include <cstdint>
#include <iostream>
#include <limits>
#include <random>
#include <sstream>
#include <vector>

using namespace ioad;

static Instance make_random_multigraph(int n, int d, int64_t B, uint64_t seed) {
    std::mt19937_64 rng(seed);
    Instance inst;
    inst.n = n;
    inst.root = 0;
    inst.B = B;
    inst.index_base = 1;
    inst.in_arcs.assign(n, {});
    inst.out_arcs.assign(n, {});

    auto add = [&](int u, int v, int64_t c, int64_t c_hat, int64_t b) {
        Permission p;
        p.id = static_cast<int>(inst.perms.size());
        p.orig_id = p.id + 1;
        p.tail = u;
        p.head = v;
        p.c = c;
        p.c_hat = c_hat;
        p.b = b;
        p.s = c - c_hat;
        inst.perms.push_back(p);
        inst.in_arcs[v].push_back(p.id);
        inst.out_arcs[u].push_back(p.id);
    };

    // Spanning tree backbone
    for (int v = 1; v < n; ++v) {
        int u = static_cast<int>(rng() % v);
        int64_t c = 50 + static_cast<int64_t>(rng() % 500);
        int64_t s = 1 + static_cast<int64_t>(rng() % (c - 1));
        int64_t b = (rng() % 10 == 0) ? 0 : static_cast<int64_t>(1 + rng() % 120);
        add(u, v, c, c - s, b);
    }

    // Extra edges including parallel edges and some b > B
    for (int v = 1; v < n; ++v) {
        for (int k = 1; k < d; ++k) {
            int u = static_cast<int>(rng() % n);
            if (u == v) u = (u + 1) % n;
            int64_t c = 50 + static_cast<int64_t>(rng() % 500);
            int64_t s = 1 + static_cast<int64_t>(rng() % (c - 1));
            int64_t b;
            int r = static_cast<int>(rng() % 20);
            if (r == 0) b = 0;
            else if (r == 1) b = B + 10; // unaffordable press
            else b = static_cast<int64_t>(1 + rng() % 120);
            add(u, v, c, c - s, b);
        }
    }
    inst.m = static_cast<int>(inst.perms.size());
    return inst;
}

static void test_edmonds_nested_cycles() {
    // Classic tricky instance with nested cycles & parallel arcs
    std::string data =
        "5 10 1 100\n"
        "1 2 100 50 10\n"
        "2 3 10 5 10\n"
        "3 4 10 5 10\n"
        "4 2 10 5 10\n"   // cycle 2-3-4 (total 30)
        "1 3 50 25 10\n"  // best entry into 2-3-4 is 1->3 (cost 50, breaks 2->3)
        "4 5 10 5 10\n"
        "5 3 10 5 10\n"   // outer cycle involving 5
        "1 5 60 30 10\n"
        "1 3 55 20 10\n"  // parallel edge 1->3 (more expensive c)
        "2 5 80 40 10\n";

    std::istringstream iss(data);
    Instance inst = read_instance(iss);
    assert(check_reachability(inst));

    std::vector<int64_t> w(inst.m);
    for (int p = 0; p < inst.m; ++p) w[p] = inst.perms[p].c;

    auto pi = chu_liu_edmonds(inst, w);
    assert(!pi.empty());
    int64_t total = 0;
    for (int v = 0; v < inst.n; ++v) {
        if (v == inst.root) {
            assert(pi[v] == -1);
        } else {
            total += inst.perms[pi[v]].c;
        }
    }
    // Optimal arborescence: 1->3 (50), 3->4 (10), 4->2 (10), 4->5 (10) => total = 80
    assert(total == 80);
    std::cout << "[PASS] test_edmonds_nested_cycles (opt=" << total << ")\n";
}

static void test_edmonds_vs_bruteforce_small() {
    // Compare Chu-Liu/Edmonds against brute-force enumeration over all parent vectors for n=6
    for (uint64_t seed = 1; seed <= 15; ++seed) {
        Instance inst = make_random_multigraph(6, 4, 100, seed);
        std::vector<int64_t> w(inst.m);
        for (int p = 0; p < inst.m; ++p) w[p] = inst.perms[p].c;
        auto pi = chu_liu_edmonds(inst, w);
        assert(!pi.empty());

        int64_t cle_cost = 0;
        for (int v = 1; v < inst.n; ++v) cle_cost += w[pi[v]];

        // Brute-force all combinations of incoming arcs for v = 1..5
        int64_t bf_best = std::numeric_limits<int64_t>::max();
        std::vector<int> cur(inst.n, -1);
        auto dfs = [&](auto&& self, int v, int64_t acc) -> void {
            if (v == inst.n) {
                // Verify acyclic
                for (int u = 1; u < inst.n; ++u) {
                    int x = u;
                    int steps = 0;
                    while (x != 0 && steps <= inst.n) {
                        x = inst.perms[cur[x]].tail;
                        ++steps;
                    }
                    if (x != 0) return;
                }
                if (acc < bf_best) bf_best = acc;
                return;
            }
            for (int pid : inst.in_arcs[v]) {
                cur[v] = pid;
                self(self, v + 1, acc + w[pid]);
            }
        };
        dfs(dfs, 1, 0);
        assert(cle_cost == bf_best);
    }
    std::cout << "[PASS] test_edmonds_vs_bruteforce_small (15 random multigraphs)\n";
}

static void test_fenwick_vs_bruteforce_greedy() {
    Instance inst = make_random_multigraph(50, 8, 900, 777);
    std::vector<int64_t> w(inst.m);
    for (int p = 0; p < inst.m; ++p) w[p] = inst.perms[p].c;
    std::vector<int> pi = chu_liu_edmonds(inst, w);
    assert(!pi.empty());

    FenwickPrefixGreedy fen(inst);
    fen.reset_from_arborescence(pi);
    assert(fen.f_tilde() == eval_prefix_greedy_exact_ref(inst, pi));

    std::mt19937_64 rng(999);
    int checks = 0;
    for (int it = 0; it < 20000; ++it) {
        int j = 1 + static_cast<int>(rng() % (inst.n - 1));
        const auto& inc = inst.in_arcs[j];
        int cand = inc[rng() % inc.size()];
        int old_p = pi[j];
        if (cand == old_p) continue;
        // Cycle check
        int cur = inst.perms[cand].tail;
        bool cyc = false;
        while (cur != inst.root) {
            if (cur == j) { cyc = true; break; }
            cur = inst.perms[pi[cur]].tail;
        }
        if (cyc) continue;

        fen.swap_arc(old_p, cand);
        pi[j] = cand;
        int64_t f_inc = fen.f_tilde();
        int64_t f_ref = eval_prefix_greedy_exact_ref(inst, pi);
        assert(f_inc == f_ref);
        ++checks;
    }
    std::cout << "[PASS] test_fenwick_vs_bruteforce_greedy (" << checks << " valid swaps verified)\n";
}

static void test_knapsack_dp_vs_bruteforce() {
    for (uint64_t seed = 10; seed < 25; ++seed) {
        Instance inst = make_random_multigraph(16, 4, 250, seed);
        std::vector<int64_t> w(inst.m);
        for (int p = 0; p < inst.m; ++p) w[p] = inst.perms[p].c;
        std::vector<int> pi = chu_liu_edmonds(inst, w);
        assert(!pi.empty());

        std::vector<int64_t> dp_buf;
        int64_t dp_val = solve_exact_cost_dp(inst, pi, dp_buf);
        Solution sol = build_exact_solution(inst, pi);
        assert(sol.exact_cost == dp_val);

        // Brute-force all 2^(n-1) subsets of active arcs
        int k = inst.n - 1;
        int64_t total_c = 0;
        std::vector<int> arcs;
        for (int v = 1; v < inst.n; ++v) {
            arcs.push_back(pi[v]);
            total_c += inst.perms[pi[v]].c;
        }
        int64_t bf_best_cost = total_c;
        for (int mask = 0; mask < (1 << k); ++mask) {
            int64_t sb = 0, ss = 0;
            for (int i = 0; i < k; ++i) {
                if ((mask >> i) & 1) {
                    sb += inst.perms[arcs[i]].b;
                    ss += inst.perms[arcs[i]].s;
                }
            }
            if (sb <= inst.B && total_c - ss < bf_best_cost) {
                bf_best_cost = total_c - ss;
            }
        }
        assert(dp_val == bf_best_cost);

        // Verify greedy error bound: f_tilde - exact <= max_p s_p
        int64_t max_s = 0;
        for (int pid : arcs) {
            if (inst.perms[pid].b <= inst.B) {
                max_s = std::max(max_s, inst.perms[pid].s);
            }
        }
        int64_t f_tilde = eval_prefix_greedy_exact_ref(inst, pi);
        assert(f_tilde >= dp_val);
        assert(f_tilde - dp_val <= max_s);
    }
    std::cout << "[PASS] test_knapsack_dp_vs_bruteforce (15 instances, value + reconstruction + error bound)\n";
}

static void test_knapsack_reconstruction_large() {
    for (uint64_t seed = 500; seed < 505; ++seed) {
        Instance inst = make_random_multigraph(200, 6, 8000, seed);
        std::vector<int64_t> w(inst.m);
        for (int p = 0; p < inst.m; ++p) w[p] = inst.perms[p].c;
        auto pi = chu_liu_edmonds(inst, w);
        assert(!pi.empty());

        std::vector<int64_t> dp_buf;
        int64_t val = solve_exact_cost_dp(inst, pi, dp_buf);
        Solution sol = build_exact_solution(inst, pi);
        assert(sol.exact_cost == val);

        // Independently recompute cost and budget from sol.F and sol.I
        int64_t used_b = 0;
        int64_t total_c = 0;
        int64_t total_s = 0;
        for (int pid : sol.F) total_c += inst.perms[pid].c;
        for (int pid : sol.I) {
            used_b += inst.perms[pid].b;
            total_s += inst.perms[pid].s;
        }
        assert(used_b <= inst.B);
        assert(total_c - total_s == sol.exact_cost);
    }
    std::cout << "[PASS] test_knapsack_reconstruction_large (5 instances n=200, B=8000)\n";
}

int main() {
    test_edmonds_nested_cycles();
    test_edmonds_vs_bruteforce_small();
    test_fenwick_vs_bruteforce_greedy();
    test_knapsack_dp_vs_bruteforce();
    test_knapsack_reconstruction_large();
    std::cout << "ALL UNIT TESTS PASSED!\n";
    return 0;
}
