#pragma once

#include "ioad_io.hpp"

#include <cstdint>
#include <limits>
#include <queue>
#include <vector>

namespace ioad {

// Checks whether every office in E is reachable from inst.root via BFS.
inline bool check_reachability(const Instance& inst) {
    if (inst.n <= 1) return true;
    std::vector<uint8_t> visited(inst.n, 0);
    std::queue<int> q;
    visited[inst.root] = 1;
    q.push(inst.root);
    int reached = 1;

    while (!q.empty()) {
        int u = q.front();
        q.pop();
        for (int pid : inst.out_arcs[u]) {
            int v = inst.perms[pid].head;
            if (!visited[v]) {
                visited[v] = 1;
                ++reached;
                q.push(v);
            }
        }
    }
    return reached == inst.n;
}

namespace detail {

struct CleEdge {
    int u;        // tail in current contracted graph
    int v;        // head in current contracted graph
    int64_t w;    // reduced weight in current contracted graph
    int orig_idx; // index into parent level's edge list
};

// Recursive Chu-Liu/Edmonds minimum spanning arborescence on a directed multigraph.
// Returns vector `res` of size `num_v`, where `res[root] = -1` and for v != root,
// `res[v]` is the index in `edges` of the incoming arc chosen for v.
// Returns an empty vector if no spanning arborescence exists.
inline std::vector<int> solve_cle_recursive(int num_v, int root, const std::vector<CleEdge>& edges) {
    constexpr int64_t INF = std::numeric_limits<int64_t>::max();
    std::vector<int> best_in(num_v, -1);
    std::vector<int64_t> best_w(num_v, INF);

    for (int i = 0; i < static_cast<int>(edges.size()); ++i) {
        const auto& e = edges[i];
        if (e.v == root || e.u == e.v) continue;
        if (e.w < best_w[e.v]) {
            best_w[e.v] = e.w;
            best_in[e.v] = i;
        }
    }

    for (int v = 0; v < num_v; ++v) {
        if (v != root && best_in[v] == -1) {
            return {}; // Unreachable vertex -> infeasible
        }
    }

    // Detect directed cycles in the chosen incoming arcs
    std::vector<int> vis(num_v, -1);
    std::vector<int> comp(num_v, -1);
    int cycle_cnt = 0;

    for (int v = 0; v < num_v; ++v) {
        if (v == root || vis[v] != -1) continue;
        int cur = v;
        while (cur != root && vis[cur] == -1) {
            vis[cur] = v;
            cur = edges[best_in[cur]].u;
        }
        if (cur != root && vis[cur] == v) {
            int c = cur;
            do {
                comp[c] = cycle_cnt;
                c = edges[best_in[c]].u;
            } while (c != cur);
            ++cycle_cnt;
        }
    }

    if (cycle_cnt == 0) {
        best_in[root] = -1;
        return best_in;
    }

    int next_id = cycle_cnt;
    for (int v = 0; v < num_v; ++v) {
        if (comp[v] == -1) comp[v] = next_id++;
    }
    int new_root = comp[root];

    std::vector<CleEdge> sub_edges;
    sub_edges.reserve(edges.size());
    for (int i = 0; i < static_cast<int>(edges.size()); ++i) {
        const auto& e = edges[i];
        int U = comp[e.u];
        int V = comp[e.v];
        if (U == V || V == new_root) continue;
        int64_t new_w = e.w;
        if (V < cycle_cnt) {
            new_w -= best_w[e.v];
        }
        sub_edges.push_back(CleEdge{U, V, new_w, i});
    }

    std::vector<int> sub_res = solve_cle_recursive(next_id, new_root, sub_edges);
    if (sub_res.empty()) {
        return {};
    }

    // Expand contracted cycles back to original vertices
    std::vector<int> res = best_in;
    res[root] = -1;
    for (int V = 0; V < next_id; ++V) {
        if (V == new_root) continue;
        const auto& se = sub_edges[sub_res[V]];
        const auto& orig = edges[se.orig_idx];
        res[orig.v] = se.orig_idx;
    }
    return res;
}

} // namespace detail

// Computes a minimum-weight spanning arborescence rooted at inst.root using
// Chu-Liu/Edmonds for the supplied permission weights `weights[p]`.
// Returns parent permission vector `pi` of size inst.n (`pi[root] = -1`,
// `pi[j] = permission_id` for j != root), or empty vector if infeasible.
inline std::vector<int> chu_liu_edmonds(const Instance& inst, const std::vector<int64_t>& weights) {
    std::vector<detail::CleEdge> edges;
    edges.reserve(inst.m);
    for (int p = 0; p < inst.m; ++p) {
        const auto& perm = inst.perms[p];
        if (perm.head == inst.root || perm.tail == perm.head) continue;
        edges.push_back(detail::CleEdge{perm.tail, perm.head, weights[p], p});
    }

    std::vector<int> sel = detail::solve_cle_recursive(inst.n, inst.root, edges);
    if (sel.empty()) {
        return {};
    }

    std::vector<int> pi(inst.n, -1);
    for (int v = 0; v < inst.n; ++v) {
        if (v == inst.root) continue;
        pi[v] = edges[sel[v]].orig_idx;
    }
    return pi;
}

} // namespace ioad
