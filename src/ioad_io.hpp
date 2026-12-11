#pragma once

#include <cstdint>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace ioad {

// Represents a single authentication permission p = (t(p), h(p)).
// Permissions are distinct objects identified by their 0-based index `id`
// (and original 1-based position `orig_id` in the input file), allowing
// parallel permissions between the same pair of offices.
struct Permission {
    int id = 0;        // 0-based internal index
    int orig_id = 1;   // 1-based index in input file
    int tail = 0;      // t(p): origin office (0-based internally)
    int head = 0;      // h(p): destination office (0-based internally)
    int64_t c = 0;     // c_p: administrative cost >= 0
    int64_t c_hat = 0; // \hat{c}_p: reduced cost with press, 0 <= c_hat < c
    int64_t b = 0;     // b_p: press installation cost >= 0
    int64_t s = 0;     // s_p = c_p - c_hat_p > 0: savings
};

struct Instance {
    int n = 0;            // number of offices E = {0, ..., n-1}
    int m = 0;            // number of permissions |P|
    int root = 0;         // q: Imperial Archive (0-based internally)
    int64_t B = 0;        // total press budget
    int index_base = 1;   // 1 if offices in input are 1..n, 0 if 0..n-1
    std::vector<Permission> perms;
    std::vector<std::vector<int>> in_arcs;  // delta^-(j)
    std::vector<std::vector<int>> out_arcs; // delta^+(j)
};

struct Solution {
    bool feasible = false;
    int64_t exact_cost = 0;
    std::vector<int> F; // 0-based permission IDs used in arborescence
    std::vector<int> I; // 0-based permission IDs with installed press (I \subseteq F)
};

// Reads an IOAD instance from an input stream.
//
// Supported text format (comment lines starting with '#' or blank lines are ignored):
//   Line 1 (header): n m q B
//     where:
//       n = number of offices
//       m = number of permissions
//       q = root office (Imperial Archive)
//       B = total press budget
//   Next m lines (one per permission p = 1..m):
//     t h c c_hat b
//     where:
//       t     = origin office t(p)
//       h     = destination office h(p)
//       c     = administrative cost c_p
//       c_hat = reduced cost \hat{c}_p
//       b     = press installation cost b_p
//
// Auto-detects 0-based vs 1-based vertex indexing:
//   - If any office index == 0, assumes 0-based [0, n-1].
//   - Otherwise assumes 1-based [1, n] and converts internally to [0, n-1].
//
// NOTE: If the official course instances use a different column order or header,
// only this function and `write_solution` need to be adapted.
inline Instance read_instance(std::istream& in) {
    auto next_data_line = [&](std::string& line) -> bool {
        while (std::getline(in, line)) {
            auto pos = line.find_first_not_of(" \t\r\n");
            if (pos == std::string::npos) continue;
            if (line[pos] == '#') continue;
            return true;
        }
        return false;
    };

    std::string line;
    if (!next_data_line(line)) {
        throw std::runtime_error("Empty input: missing header line (n m q B).");
    }

    Instance inst;
    int raw_root = 0;
    {
        std::istringstream iss(line);
        if (!(iss >> inst.n >> inst.m >> raw_root >> inst.B)) {
            throw std::runtime_error("Invalid header line: expected 'n m q B'.");
        }
    }
    if (inst.n <= 0 || inst.m < 0 || inst.B < 0) {
        throw std::runtime_error("Invalid header values (n <= 0, m < 0, or B < 0).");
    }

    struct RawArc {
        int u, v;
        int64_t c, c_hat, b;
    };
    std::vector<RawArc> raw;
    raw.reserve(inst.m);

    bool seen_zero = (raw_root == 0);
    int max_vertex = raw_root;
    int min_vertex = raw_root;

    for (int i = 0; i < inst.m; ++i) {
        if (!next_data_line(line)) {
            throw std::runtime_error("Unexpected EOF while reading permissions.");
        }
        std::istringstream iss(line);
        RawArc a;
        if (!(iss >> a.u >> a.v >> a.c >> a.c_hat >> a.b)) {
            throw std::runtime_error("Invalid permission line at index " + std::to_string(i + 1));
        }
        if (a.u == 0 || a.v == 0) seen_zero = true;
        if (a.u > max_vertex) max_vertex = a.u;
        if (a.v > max_vertex) max_vertex = a.v;
        if (a.u < min_vertex) min_vertex = a.u;
        if (a.v < min_vertex) min_vertex = a.v;
        raw.push_back(a);
    }

    if (seen_zero) {
        inst.index_base = 0;
        if (min_vertex < 0 || max_vertex >= inst.n) {
            throw std::runtime_error("0-based office index out of range [0, n-1].");
        }
    } else {
        inst.index_base = 1;
        if (min_vertex < 1 || max_vertex > inst.n) {
            throw std::runtime_error("1-based office index out of range [1, n].");
        }
    }

    inst.root = raw_root - inst.index_base;
    inst.perms.resize(inst.m);
    inst.in_arcs.assign(inst.n, {});
    inst.out_arcs.assign(inst.n, {});

    for (int i = 0; i < inst.m; ++i) {
        Permission p;
        p.id = i;
        p.orig_id = i + inst.index_base;
        p.tail = raw[i].u - inst.index_base;
        p.head = raw[i].v - inst.index_base;
        p.c = raw[i].c;
        p.c_hat = raw[i].c_hat;
        p.b = raw[i].b;
        p.s = p.c - p.c_hat;
        if (p.c < 0 || p.c_hat < 0 || p.b < 0 || p.c_hat >= p.c) {
            throw std::runtime_error(
                "Invalid cost data at permission " + std::to_string(i + 1) +
                ": require 0 <= c_hat < c and b >= 0.");
        }
        inst.perms[i] = p;
        inst.in_arcs[p.head].push_back(i);
        inst.out_arcs[p.tail].push_back(i);
    }

    return inst;
}

// Writes a solution in a clean, human- and machine-readable format:
//   If infeasible:
//     INFEASIBLE
//   If feasible:
//     <exact_cost>
//     <|F|> <|I|>
//     <space-separated permission IDs in F (using instance index_base)>
//     <space-separated permission IDs in I (using instance index_base)>
inline void write_solution(std::ostream& out, const Instance& inst, const Solution& sol) {
    if (!sol.feasible) {
        out << "INFEASIBLE\n";
        return;
    }
    out << sol.exact_cost << "\n";
    out << sol.F.size() << " " << sol.I.size() << "\n";
    for (size_t k = 0; k < sol.F.size(); ++k) {
        if (k > 0) out << ' ';
        out << (sol.F[k] + inst.index_base);
    }
    out << "\n";
    for (size_t k = 0; k < sol.I.size(); ++k) {
        if (k > 0) out << ' ';
        out << (sol.I[k] + inst.index_base);
    }
    out << "\n";
}

inline Solution read_solution(std::istream& in, const Instance& inst) {
    Solution sol;
    std::string first_token;
    if (!(in >> first_token)) {
        throw std::runtime_error("Empty solution stream.");
    }
    if (first_token == "INFEASIBLE") {
        sol.feasible = false;
        return sol;
    }
    sol.feasible = true;
    sol.exact_cost = std::stoll(first_token);
    size_t szF = 0, szI = 0;
    if (!(in >> szF >> szI)) {
        throw std::runtime_error("Invalid solution header: expected '|F| |I|'.");
    }
    sol.F.resize(szF);
    for (size_t k = 0; k < szF; ++k) {
        int pid = 0;
        if (!(in >> pid)) {
            throw std::runtime_error("Unexpected EOF while reading F.");
        }
        sol.F[k] = pid - inst.index_base;
    }
    sol.I.resize(szI);
    for (size_t k = 0; k < szI; ++k) {
        int pid = 0;
        if (!(in >> pid)) {
            throw std::runtime_error("Unexpected EOF while reading I.");
        }
        sol.I[k] = pid - inst.index_base;
    }
    return sol;
}

} // namespace ioad
