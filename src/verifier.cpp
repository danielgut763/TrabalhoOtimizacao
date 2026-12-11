#include "ioad_io.hpp"

#include <cstdint>
#include <fstream>
#include <iostream>
#include <queue>
#include <string>
#include <unordered_set>
#include <vector>

// Independent solution verifier for IOAD (Imperial Office of Authentic Documents).
// Usage: verifier <instance_file> <solution_file>
// Exit code 0 if valid, non-zero if invalid.

static bool is_instance_feasible_bfs(const ioad::Instance& inst) {
    std::vector<uint8_t> vis(inst.n, 0);
    std::queue<int> q;
    vis[inst.root] = 1;
    q.push(inst.root);
    int cnt = 1;
    while (!q.empty()) {
        int u = q.front();
        q.pop();
        for (int pid : inst.out_arcs[u]) {
            int v = inst.perms[pid].head;
            if (!vis[v]) {
                vis[v] = 1;
                ++cnt;
                q.push(v);
            }
        }
    }
    return cnt == inst.n;
}

int main(int argc, char** argv) {
    if (argc < 3) {
        std::cerr << "Usage: " << argv[0] << " <instance_file> <solution_file>\n";
        return 2;
    }

    try {
        std::ifstream fin_inst(argv[1]);
        if (!fin_inst) {
            std::cerr << "FAIL: cannot open instance file: " << argv[1] << "\n";
            return 1;
        }
        ioad::Instance inst = ioad::read_instance(fin_inst);

        std::ifstream fin_sol(argv[2]);
        if (!fin_sol) {
            std::cerr << "FAIL: cannot open solution file: " << argv[2] << "\n";
            return 1;
        }
        ioad::Solution sol = ioad::read_solution(fin_sol, inst);

        if (!sol.feasible) {
            if (is_instance_feasible_bfs(inst)) {
                std::cerr << "FAIL: solution claims INFEASIBLE, but all offices are reachable from q.\n";
                return 1;
            }
            std::cout << "OK: verified INFEASIBLE instance.\n";
            return 0;
        }

        // 1. Validate F
        if (static_cast<int>(sol.F.size()) != inst.n - 1) {
            std::cerr << "FAIL: |F| = " << sol.F.size() << ", expected n - 1 = " << (inst.n - 1) << ".\n";
            return 1;
        }

        std::unordered_set<int> setF;
        std::vector<int> in_deg(inst.n, 0);
        std::vector<std::vector<int>> adj(inst.n);

        for (int pid : sol.F) {
            if (pid < 0 || pid >= inst.m) {
                std::cerr << "FAIL: permission ID out of range in F: " << pid << ".\n";
                return 1;
            }
            if (!setF.insert(pid).second) {
                std::cerr << "FAIL: duplicate permission ID in F: " << pid << ".\n";
                return 1;
            }
            const auto& p = inst.perms[pid];
            if (p.tail == p.head) {
                std::cerr << "FAIL: self-loop permission in F: " << pid << ".\n";
                return 1;
            }
            if (p.head == inst.root) {
                std::cerr << "FAIL: permission in F enters root q: " << pid << ".\n";
                return 1;
            }
            in_deg[p.head]++;
            adj[p.tail].push_back(p.head);
        }

        for (int j = 0; j < inst.n; ++j) {
            if (j == inst.root) {
                if (in_deg[j] != 0) {
                    std::cerr << "FAIL: root q has non-zero in-degree " << in_deg[j] << ".\n";
                    return 1;
                }
            } else {
                if (in_deg[j] != 1) {
                    std::cerr << "FAIL: office " << j << " has in-degree " << in_deg[j] << " (expected 1).\n";
                    return 1;
                }
            }
        }

        // Check reachability from q using ONLY arcs in F (with |F| = n - 1 this guarantees acyclicity)
        std::vector<uint8_t> vis(inst.n, 0);
        std::queue<int> q;
        vis[inst.root] = 1;
        q.push(inst.root);
        int reached = 1;
        while (!q.empty()) {
            int u = q.front();
            q.pop();
            for (int v : adj[u]) {
                if (!vis[v]) {
                    vis[v] = 1;
                    ++reached;
                    q.push(v);
                }
            }
        }
        if (reached != inst.n) {
            std::cerr << "FAIL: F is not a spanning arborescence (only " << reached
                      << " of " << inst.n << " offices reachable from q).\n";
            return 1;
        }

        // 2. Validate I \subseteq F and budget constraint
        std::unordered_set<int> setI;
        int64_t total_b = 0;
        for (int pid : sol.I) {
            if (pid < 0 || pid >= inst.m) {
                std::cerr << "FAIL: permission ID out of range in I: " << pid << ".\n";
                return 1;
            }
            if (!setI.insert(pid).second) {
                std::cerr << "FAIL: duplicate permission ID in I: " << pid << ".\n";
                return 1;
            }
            if (setF.find(pid) == setF.end()) {
                std::cerr << "FAIL: press installed on unused permission (not in F): " << pid << ".\n";
                return 1;
            }
            total_b += inst.perms[pid].b;
        }

        if (total_b > inst.B) {
            std::cerr << "FAIL: budget exceeded: sum b_p = " << total_b << " > B = " << inst.B << ".\n";
            return 1;
        }

        // 3. Recompute exact cost from scratch
        int64_t recomputed_cost = 0;
        for (int pid : sol.F) {
            const auto& p = inst.perms[pid];
            if (setI.count(pid)) {
                recomputed_cost += p.c_hat;
            } else {
                recomputed_cost += p.c;
            }
        }

        if (recomputed_cost != sol.exact_cost) {
            std::cerr << "FAIL: cost mismatch: reported=" << sol.exact_cost
                      << ", recomputed=" << recomputed_cost << ".\n";
            return 1;
        }

        std::cout << "OK: valid solution | cost=" << recomputed_cost
                  << " | |F|=" << sol.F.size()
                  << " | |I|=" << sol.I.size()
                  << " | budget=" << total_b << "/" << inst.B << "\n";
        return 0;
    } catch (const std::exception& ex) {
        std::cerr << "FAIL: exception: " << ex.what() << "\n";
        return 1;
    }
}
