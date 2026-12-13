# Entrega Final — INF05010 Otimização Combinatória (2026/2)

**Problema:** O Escritório Imperial de Documentos Autênticos (IOAD)  
**Autor:** Daniel Gutschwager — Instituto de Informática (UFRGS)

## Conteúdo da Entrega

```text
entrega_final/
├── Relatorio_IOAD_SOBRAPO.pdf         # Relatório final (formato SOBRAPO, 10 páginas, 11 pt, com declaração de IA)
├── Apresentacao_Matematica_IOAD.pdf   # Apresentação em PDF
├── README.md                          # Este arquivo com instruções de compilação e execução
├── build.ps1                          # Script de compilação (g++ -std=c++17 -O2) e testes unitários
├── src/                               # Meta-heurística Simulated Annealing e verificador (C++17, sem deps externas)
│   ├── ioad_io.hpp                    # Leitura/escrita de instâncias e soluções
│   ├── edmonds.hpp                    # BFS de alcançabilidade + Chu–Liu/Edmonds para multidígrafos
│   ├── knapsack.hpp                   # Avaliador incremental O(log m) (2 Fenwick Trees) + DP exata O((n-1)B)
│   ├── sa_ioad.cpp                    # Solver principal Simulated Annealing
│   └── verifier.cpp                   # Verificador independente de viabilidade e custo exato
├── tests/
│   └── test_components.cpp            # Testes unitários (Edmonds, Fenwick, DP exata e reconstrução)
├── scripts/
│   ├── solve_milp.py                  # Modelo MILP (F1) + relaxação LP por cortes dirigidos (F2) via SciPy/HiGHS
│   ├── gen_instances.py               # Gerador de instâncias sintéticas
│   ├── run_experiments.py             # Pipeline automatizado de experimentos e verificação
│   ├── plot_results.py                # Geração dos gráficos de análise
│   └── build_report.py                # Gerador do relatório em PDF
├── instances_synth/                   # 7 instâncias sintéticas testadas (n = 15 a 500, m até 5.988)
├── resultados/
│   ├── tabela_consolidada_30s.csv     # Resumo consolidado correspondente às Tabelas 1 e 2 do relatório
│   ├── bateria_8s_e_milp/             # Soluções (.sol) e protocolos (.json) do MILP (F1/F2) e SA (8 s)
│   └── bateria_30s_n500/              # Soluções (.sol) e protocolos (.json) do SA com limite de 30 s em n=500
└── figuras/                           # Gráficos de resultados em alta resolução
```

## Compilação e Execução (Software Livre)

### 1. Meta-heurística Simulated Annealing e Verificador (C++17)

Requisitos: `g++` com suporte a C++17 (sem bibliotecas proprietárias ou externas).

```powershell
# Compilar e rodar testes unitários (Windows PowerShell)
.\build.ps1
```

Ou manualmente em qualquer sistema (Windows/Linux/macOS):

```bash
g++ -std=c++17 -O2 -Wall -Wextra src/sa_ioad.cpp -o sa_ioad
g++ -std=c++17 -O2 -Wall -Wextra src/verifier.cpp -o verifier
```

Execução (lê da entrada padrão, imprime a melhor solução na saída padrão e salva no primeiro argumento):

```bash
./sa_ioad saida.sol --seed 1000 --time 30 --r 0.98 --kappa 50 --pi 0.90 --pf 0.02 --elite 20 --reheat 0 < instances_synth/synth_large_500.txt
./verifier instances_synth/synth_large_500.txt saida.sol
```

### 2. Modelo Matemático MILP $(F_1)$ e Cortes $(F_2)$ (Python + HiGHS)

Requisitos: Python 3 + `numpy` + `scipy` (backend livre HiGHS).

```bash
python scripts/solve_milp.py instances_synth/synth_small_25.txt --time 15 --f2-lp --sol-out milp.sol
./verifier instances_synth/synth_small_25.txt milp.sol
```
