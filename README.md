# IOAD — O Escritório Imperial de Documentos Autênticos

Implementação completa do trabalho de **INF05010 — Otimização Combinatória (2026/2)** baseada integralmente em:
- [formulacao-Gustavo-Daniel.pdf](formulacao-Gustavo-Daniel.pdf) (Formulações matemáticas $(F_1)$ e $(F_2)$ + pré-processamento e fortalecimento)
- [proposta-ioad-simann.pdf](proposta-ioad-simann.pdf) (Meta-heurística Simulated Annealing em C++17 com avaliação incremental por duas árvores de Fenwick e arquivo elite avaliado por programação dinâmica exata)

## Estrutura do Projeto

```text
.
├── src/
│   ├── ioad_io.hpp         # Leitura/escrita de instâncias e soluções (módulo isolado)
│   ├── edmonds.hpp         # BFS de alcançabilidade + Chu-Liu/Edmonds para multidígrafos
│   ├── knapsack.hpp        # FenwickPrefixGreedy O(log m) + DP exata O((n-1)B)
│   ├── sa_ioad.cpp         # Solver principal Simulated Annealing (C++17, sem dependências)
│   └── verifier.cpp        # Verificador independente de viabilidade e custo exato
├── tests/
│   └── test_components.cpp # Testes unitários (Edmonds, Fenwick, DP, reconstrução)
├── scripts/
│   ├── solve_milp.py       # Modelo MILP (F1) + relaxação LP por cortes (F2) via SciPy/HiGHS
│   ├── gen_instances.py    # Gerador de instâncias sintéticas (n=15..500, m até 5988)
│   └── run_experiments.py  # Pipeline experimental (MILP + SA ref vs SA reheat + verificador)
├── build.ps1                      # Compilação com g++ -std=c++17 -O2 e execução dos testes
├── GUIA_COMPLETO_IOAD.md          # Guia técnico minucioso de estudo e apresentação oral
├── EXPLICACAO_SUPER_DIDATICA.md   # Explicação ilustrada e super didática (com imagens)
└── imagens/                       # Ilustrações didáticas do trabalho
```

## Compilação

Requisitos: `g++` com suporte a C++17 (sem bibliotecas externas).

```powershell
.\build.ps1
```

Ou manualmente:
```powershell
g++ -std=c++17 -O2 -Wall -Wextra src/sa_ioad.cpp -o build/sa_ioad.exe
g++ -std=c++17 -O2 -Wall -Wextra src/verifier.cpp -o build/verifier.exe
```

## Uso do Solver (Simulated Annealing)

A instância é lida da entrada padrão (`stdin`), a melhor solução é impressa na saída padrão (`stdout`) e, se informado, salva no arquivo passado como primeiro argumento da linha de comando:

```powershell
Get-Content instances_synth\synth_med_100.txt | .\build\sa_ioad.exe saida.sol --seed 42 --time 300 --r 0.98 --kappa 50 --pi 0.9 --pf 0.02 --delta 0.2 --init 0 --elite 20 --exact-period 1 --reheat 0
```

Verificar uma solução de forma independente:
```powershell
.\build\verifier.exe instances_synth\synth_med_100.txt saida.sol
```

## Uso do Modelo Matemático (MILP F1 e LP F2)

```powershell
python scripts/solve_milp.py instances_synth/synth_small_25.txt --time 300 --f2-lp --sol-out milp.sol
.\build\verifier.exe instances_synth\synth_small_25.txt milp.sol
```

## Formato de Entrada/Saída

O formato adotado em `src/ioad_io.hpp` e `scripts/solve_milp.py` (detectando automaticamente indexação 0-based ou 1-based):

**Entrada (instância):**
```text
n m q B
t_1 h_1 c_1 c_hat_1 b_1
...
t_m h_m c_m c_hat_m b_m
```

**Saída (solução):**
```text
custo_exato
|F| |I|
p_1 p_2 ... p_{|F|}
q_1 q_2 ... q_{|I|}
```
(Ou `INFEASIBLE` se não existir arborescência geradora a partir de `q`.)

> **Adaptação às instâncias oficiais `ioad01`–`ioad12`:** caso os arquivos oficiais da disciplina utilizem ordem de colunas ou cabeçalho diferente, basta ajustar `read_instance` / `write_solution` em `src/ioad_io.hpp` e `scripts/solve_milp.py` — todo o núcleo algorítmico permanece intocado.
