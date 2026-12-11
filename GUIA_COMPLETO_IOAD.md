# Guia Minucioso de Estudo, Compreensão e Apresentação — Trabalho IOAD

**Disciplina:** INF05010 — Otimização Combinatória (2026/2)  
**Problema:** O Escritório Imperial de Documentos Autênticos (*Imperial Office of Authentic Documents* — IOAD)  
**Integrantes:** Gustavo Pranstete Jacome De Souza, Daniel Gutschwager  
**Documentos base:** `formulacao-Gustavo-Daniel.pdf` e `proposta-ioad-simann.pdf`

---

## Sumário

1. [Entendendo o Problema IOAD pela Intuição e pela Matemática](#1-entendendo-o-problema-ioad-pela-intuição-e-pela-matemática)
2. [Formulação Matemática: $(F_1)$, Pré-processamento e $(F_2)$](#2-formulação-matemática-f_1-pré-processamento-e-f_2)
3. [Meta-heurística Simulated Annealing: Cada Escolha Explicada em Detalhes](#3-meta-heurística-simulated-annealing-cada-escolha-explicada-em-detalhes)
4. [Mapa Completo do Código Implementado](#4-mapa-completo-do-código-implementado)
5. [Validação Experimental e Resultados Observados](#5-validação-experimental-e-resultados-observados)
6. [Como Explicar o Trabalho na Apresentação Oral (Roteiro + 12 Perguntas da Banca)](#6-como-explicar-o-trabalho-na-apresentação-oral-roteiro--12-perguntas-da-banca)

---

## 1. Entendendo o Problema IOAD pela Intuição e pela Matemática

### 1.1 A história traduzida em Teoria dos Grafos

Imagine um império com $n$ escritórios, representados pelo conjunto de vértices $E = \{1, 2, \dots, n\}$. Um desses escritórios, chamado $q \in E$, é o **Arquivo Imperial**, o único que possui o documento original autêntico.

Todos os demais $n - 1$ escritórios precisam receber **exatamente uma cópia autêntica**, que deve descender (direta ou indiretamente) do original guardado em $q$. Para enviar uma cópia de um escritório $i$ para um escritório $j$, existe um conjunto $P$ de $m$ **permissões de autenticação** (arcos dirigidos).

> **Detalhe sutil muito importante:** podem existir **permissões paralelas** entre o mesmo par de escritórios $(i, j)$ (por exemplo, dois canais burocráticos diferentes de $i$ para $j$ com custos e prensas diferentes). Por isso, $P$ é tratado como um conjunto de objetos distintos indexados pela posição na entrada — um **multidígrafo** — e não simplesmente um subconjunto de $E \times E$. Para cada permissão $p \in P$, escrevemos:
> - $t(p)$ (*tail*): escritório de **origem**;
> - $h(p)$ (*head*): escritório de **destino**.

### 1.2 O que é uma arborescência geradora?

Se escolhermos um subconjunto de permissões $F \subseteq P$ tal que:
1. Nenhum arco entra na raiz $q$ (pois ela já tem o original);
2. Todo escritório $j \neq q$ tem **exatamente um** arco entrando nele ($\text{grau de entrada} = 1$);
3. Todo escritório $j \neq q$ é alcançável a partir de $q$ seguindo apenas arcos de $F$ (ou, equivalentemente, $F$ não possui ciclos dirigidos);

então $F$ é uma **arborescência geradora enraizada em $q$** (*spanning arborescence*, a versão dirigida de uma árvore geradora). Ela tem sempre exatamente $|F| = n - 1$ arcos.

### 1.3 As prensas encantadas e o orçamento $B$

Cada permissão $p \in P$ possui três parâmetros inteiros:
- $c_p \ge 0$: custo administrativo normal para usar a permissão $p$;
- $\hat{c}_p$ ($0 \le \hat{c}_p < c_p$): custo administrativo **reduzido**, válido se instalarmos uma "prensa encantada" nessa permissão;
- $b_p \ge 0$: custo de instalação dessa prensa.

Definimos a **economia** (ganho/lucro) gerada ao instalar a prensa na permissão $p$:
$$s_p = c_p - \hat{c}_p > 0.$$

Temos um orçamento total $B$ para instalar prensas. Uma solução é um par $(F, I)$ com $I \subseteq F \subseteq P$ (só faz sentido instalar prensa em permissão efetivamente usada na arborescência!) respeitando o orçamento:
$$\sum_{p \in I} b_p \le B.$$

O objetivo é minimizar o custo administrativo total:
$$\text{custo}(F, I) = \sum_{p \in F \setminus I} c_p + \sum_{p \in I} \hat{c}_p.$$

### 1.4 Por que o problema é difícil? (Os dois extremos polinomiais)

Esse é um dos pontos mais bonitos para explicar na apresentação:

- **Extremo 1 ($B = 0$):** não podemos instalar nenhuma prensa paga. O problema vira apenas encontrar a arborescência geradora mínima com custos $c_p$, o que é resolvido em **tempo polinomial** pelo algoritmo clássico de **Chu–Liu/Edmonds**.
- **Extremo 2 ($B = \infty$, sem restrição de orçamento):** como $s_p > 0$ para toda permissão, sempre compensa instalar prensa em todos os arcos usados ($I = F$). O problema vira uma arborescência geradora mínima com custos $\hat{c}_p$, também resolvido em **tempo polinomial** por Chu–Liu/Edmonds.
- **Orçamentos intermediários ($0 < B < \sum b_p$):** aqui nasce a dificuldade NP-difícil!
  - Se você **fixar** a arborescência $F$, escolher o subconjunto $I \subseteq F$ que maximiza $\sum_{p \in I} s_p$ sujeito a $\sum_{p \in I} b_p \le B$ já é exatamente o **Problema da Mochila 0-1** (NP-difícil).
  - Pior ainda: a escolha de $F$ e a escolha de $I$ estão **fortemente acopladas**. Uma arborescência barata nos custos cheios $c_p$ pode ter péssimas economias $s_p$ (ou prensas caríssimas $b_p$), enquanto uma arborescência aparentemente mais cara em $c_p$ pode conter arcos com altíssima razão economia/custo $s_p/b_p$ que, após instalar prensas, derrubam drasticamente o custo final.

---

## 2. Formulação Matemática: $(F_1)$, Pré-processamento e $(F_2)$

### 2.1 Variáveis de decisão e truque algébrico da função objetivo

Usamos três famílias de variáveis para cada permissão $p \in P$:
- $x_p \in \{0, 1\}$: vale $1$ se a permissão $p$ é usada na arborescência ($p \in F$), $0$ caso contrário;
- $y_p \in \{0, 1\}$: vale $1$ se instalamos prensa na permissão $p$ ($p \in I$), $0$ caso contrário;
- $f_p \ge 0$ (contínua): quantidade de fluxo artificial enviada pelo arco $p$ para impor conectividade.

**Truque da função objetivo:** como $I \subseteq F$, podemos somar o custo cheio $c_p$ de **todos** os arcos usados em $F$ e depois **subtrair o desconto** $s_p = c_p - \hat{c}_p$ daqueles que receberam prensa em $I$:
$$\text{custo}(F, I) = \sum_{p \in F \setminus I} c_p + \sum_{p \in I} \hat{c}_p = \sum_{p \in F} c_p - \sum_{p \in I}(c_p - \hat{c}_p) = \sum_{p \in P} c_p x_p - \sum_{p \in P} s_p y_p.$$
Isso evita produtos não lineares do tipo $c_p x_p (1 - y_p) + \hat{c}_p x_p y_p$ e torna a função objetivo perfeitamente linear!

### 2.2 Formulação Compacta com Fluxo de Uma Mercadoria $(F_1)$

$$\begin{aligned}
\min \quad & \sum_{p \in P} c_p x_p - \sum_{p \in P} s_p y_p \\
\text{s.a.} \quad & \sum_{p \in \delta^-(j)} x_p = 1, && \forall j \in E \setminus \{q\} && \text{(R1: grau de entrada = 1)} \\
& \sum_{p \in \delta^-(q)} x_p = 0, && && \text{(R2: raiz não recebe cópias)} \\
& \sum_{p \in \delta^+(q)} f_p = n - 1, && && \text{(R3: raiz emite } n-1 \text{ unidades)} \\
& \sum_{p \in \delta^-(j)} f_p - \sum_{p \in \delta^+(j)} f_p = 1, && \forall j \in E \setminus \{q\} && \text{(R4: cada escritório consome 1)} \\
& f_p \le (n - 1) x_p, && \forall p \in P && \text{(R5: fluxo só passa em arco ativo)} \\
& \sum_{p \in P} b_p y_p \le B, && && \text{(R6: mochila das prensas)} \\
& y_p \le x_p, && \forall p \in P && \text{(R7: acoplamento } I \subseteq F\text{)} \\
& x_p, y_p \in \{0, 1\}, \; f_p \ge 0, && \forall p \in P.
\end{aligned}$$

#### Por que (R1)–(R5) garantem exatamente uma arborescência geradora?
1. **(R1) + (R2)** garantem que exatamente $n - 1$ arcos são escolhidos ($|F| = n - 1$) e que todo vértice $j \neq q$ tem exatamente 1 arco entrando.
2. **Sem fluxo**, isso NÃO bastaria! Por exemplo, com $n = 4$ e raiz $1$, o conjunto $F = \{(1, 2), (3, 4), (4, 3)\}$ satisfaz (R1) e (R2), mas contém o ciclo desconexo $3 \leftrightarrow 4$ que nunca recebe o documento original de $1$.
3. **(R3) + (R4) + (R5)** imaginam que o Arquivo Imperial $q$ emite $n - 1$ "unidades de tinta/água", cada um dos outros $n - 1$ escritórios bebe exatamente $1$ unidade, e a água só pode passar por canos onde $x_p = 1$. Como cada escritório consome $1$ unidade e não gera fluxo do nada, precisa existir um caminho dirigido de $q$ até todo escritório $j$ usando apenas arcos de $F$.
4. **Fato clássico de grafos:** um dígrafo com $n$ vértices, $|F| = n - 1$ arcos, grau de entrada $1$ em todo $j \neq q$ e alcançabilidade de $q$ para todos os vértices **não pode conter ciclos** (um ciclo consumiria graus de entrada sem conectar novos vértices à raiz) e portanto é necessariamente uma **arborescência geradora enraizada em $q$**.

#### Por que (R3) é matematicamente redundante após eliminar $\delta^-(q)$?
Some a equação (R4) sobre todos os $n - 1$ vértices $j \in E \setminus \{q\}$:
$$\sum_{j \neq q} \left( \sum_{p \in \delta^-(j)} f_p - \sum_{p \in \delta^+(j)} f_p \right) = \sum_{j \neq q} 1 = n - 1.$$
Todo arco $p = (u, v)$ com $u \neq q$ e $v \neq q$ aparece uma vez com sinal $+f_p$ (em $v$) e uma vez com sinal $-f_p$ (em $u$), logo se **cancela**! Se não existem arcos entrando em $q$, os únicos termos que sobrevivem são os que saem de $q$ e entram em algum $j \neq q$, ou seja: $\sum_{p \in \delta^+(q)} f_p = n - 1$. Mantê-la no modelo ajuda na clareza e não prejudica o solver.

### 2.3 Pré-processamento e Fortalecimento (Reduções Exatas)

Todas as reduções abaixo estão implementadas em `scripts/solve_milp.py` (`preprocess_permissions` e `build_f1_matrices`) e preservam pelo menos uma solução ótima:

1. **Remoção de arcos entrando em $q$ e laços ($h(p) = q$ ou $t(p) = h(p)$):** nunca podem fazer parte de uma arborescência enraizada em $q$. Dispensa (R2).
2. **Prensas impagáveis ($b_p > B$):** nunca cabem no orçamento, portanto fixamos $y_p = 0$ (nem criamos a variável $y_p$).
3. **Prensas gratuitas ($b_p = 0$):** como $s_p > 0$ e o custo no orçamento é zero, se usarmos $p$ ($x_p = 1$) sempre vale instalar sua prensa ($y_p = 1$). Logo $y_p = x_p$, eliminando a variável $y_p$ e trocando o coeficiente de $x_p$ na função objetivo de $c_p$ para $\hat{c}_p$.
4. **Dominância entre permissões paralelas:** se duas permissões $p$ e $p'$ ligam o mesmo par $(t(p)=t(p'), h(p)=h(p'))$ e $c_p \le c_{p'}$, $\hat{c}_p \le \hat{c}_{p'}$ e $b_p \le b_{p'}$, então em qualquer solução que use $p'$, trocar $p'$ por $p$ mantém a arborescência válida, não estoura o orçamento e nunca piora o custo. Logo $p'$ é descartada.
5. **Capacidade de fluxo apertada:** um arco que sai da raiz $q$ pode precisar alimentar todos os $n - 1$ escritórios ($f_p \le (n - 1)x_p$). Porém, qualquer arco que sai de um escritório $u \neq q$ já deixa pelo menos $u$ para trás (pois $u$ consome $1$ unidade de fluxo!), então no máximo $n - 2$ escritórios podem estar abaixo dele:
   $$f_p \le (n - 2) x_p, \qquad \forall p \notin \delta^+(q).$$
   Isso aperta a relaxação linear de graça!
6. **Desigualdades de cobertura (*Cover Inequalities*):** se um conjunto $C \subseteq P$ estoura o orçamento ($\sum_{p \in C} b_p > B$), não podemos instalar todas as prensas de $C$ simultaneamente, logo $\sum_{p \in C} y_p \le |C| - 1$. Solvers modernos (como HiGHS, Gurobi, CPLEX) já separam automaticamente cortes de cobertura de mochila.

### 2.4 Formulação Alternativa por Cortes Dirigidos $(F_2)$ e a Prova de Dominância Estrita

A formulação $(F_2)$ remove completamente as variáveis de fluxo $f_p$ e substitui (R3)–(R5) pelas **restrições de corte dirigido**:
$$\sum_{p \in \delta^-(S)} x_p \ge 1, \qquad \forall \, \emptyset \neq S \subseteq E \setminus \{q\}.$$

**Intuição:** para qualquer grupo não vazio de escritórios $S$ que não contém a raiz $q$, precisa entrar pelo menos $1$ arco vindo de fora de $S$ (caso contrário $S$ ficaria isolado do Arquivo Imperial).

Como há $2^{n-1} - 1$ subconjuntos $S$ (número exponencial!), $(F_2)$ não pode ser escrita inteira de uma vez. Em vez disso, usa-se **geração dinâmica de cortes (*branch-and-cut* / *cutting planes*)**:
- Resolve-se o PL atual obtendo uma solução fracionária $\bar{x}$.
- Para cada escritório $j \neq q$, resolve-se um problema de **Fluxo Máximo / Corte Mínimo** de $q$ até $j$ na rede com capacidades $\bar{x}_p$ (em tempo polinomial, usando o algoritmo de Dinic em `scripts/solve_milp.py`).
- Se o valor do corte mínimo for $< 1$, o lado $S$ do sorvedouro ($j \in S$, $q \notin S$) define exatamente um corte violado $\sum_{p \in \delta^-(S)} \bar{x}_p < 1$, que é adicionado ao modelo!

#### Por que a relaxação linear de $(F_2)$ domina **estritamente** a de $(F_1)$? (As 3 etapas da prova do PDF)

1. **Toda solução viável de $(F_2)$ satisfaz apenas algo muito mais forte do que $(F_1)$ exige:**  
   Em $(F_1)$, se somarmos o balanço de fluxo (R4) sobre os vértices de um conjunto $S \subseteq E \setminus \{q\}$, os fluxos internos se cancelam e sobra:
   $$\sum_{p \in \delta^-(S)} f_p - \sum_{p \in \delta^+(S)} f_p = |S|.$$
   Como $f_p \ge 0$ e $f_p \le (n - 1) x_p$, isso implica apenas:
   $$(n - 1)\sum_{p \in \delta^-(S)} x_p \ge \sum_{p \in \delta^-(S)} f_p \ge |S| \implies \sum_{p \in \delta^-(S)} x_p \ge \frac{|S|}{n - 1}.$$
   Repare: quando $|S| = 2$ e $n = 500$, $(F_1)$ exige apenas que entre $\frac{2}{499} \approx 0,004$ de arco fracionário em $S$, enquanto $(F_2)$ exige $\ge 1$ inteiro!

2. **Dominância ($P_{LP}(F_2) \subseteq \text{proj}_x(P_{LP}(F_1))$):**  
   Seja $\bar{x}$ qualquer solução fracionária que satisfaz todos os cortes de $(F_2)$. Crie um sorvedouro artificial $t$ ligado a cada escritório $j \neq q$ por um arco $(j, t)$ de capacidade $1$, e dê capacidade $(n - 1)\bar{x}_p$ a cada arco original $p$. Considere qualquer corte $(V \setminus (S \cup \{t\}), S \cup \{t\})$ separando $q$ de $t$, onde $S \subseteq E \setminus \{q\}$ são os escritórios que ficaram do lado de $t$. Sua capacidade é:
   - Arcos originais entrando em $S$: $(n - 1)\sum_{p \in \delta^-(S)} \bar{x}_p$;
   - Arcos $(j, t)$ saindo de escritórios $j \notin S$ (há $n - 1 - |S|$ deles): $n - 1 - |S|$.
   - Se $S = \emptyset$, a capacidade é $n - 1$.
   - Se $S \neq \emptyset$, como $\bar{x}$ satisfaz $(F_2)$ ($\sum_{p \in \delta^-(S)} \bar{x}_p \ge 1$), a capacidade é:
     $$(n - 1)\underbrace{\sum_{p \in \delta^-(S)} \bar{x}_p}_{\ge 1} + (n - 1 - |S|) \ge (n - 1) + (n - 1 - |S|) \ge n - 1.$$
   Pelo **Teorema do Fluxo Máximo e Corte Mínimo**, é possível enviar $n - 1$ unidades de $q$ até $t$, saturando todos os arcos $(j, t)$ — ou seja, entregando exatamente $1$ unidade de fluxo a cada $j \neq q$ respeitando $f_p \le (n-1)\bar{x}_p$. Logo existe $f$ tal que $(\bar{x}, f)$ é viável em $(F_1)$!

3. **Estritude (o contraexemplo de 2 vértices):**  
   Para qualquer $n > 3$, tome dois escritórios $u, v \neq q$ que recebem arco de $q$ com valor $\bar{x}_{q,u} = \bar{x}_{q,v} = \frac{1}{n-1}$, e arcos entre si com valor $\bar{x}_{u,v} = \bar{x}_{v,u} = 1 - \frac{1}{n-1}$.
   - Grau de entrada de $u$: $\frac{1}{n-1} + (1 - \frac{1}{n-1}) = 1$ (OK!). Igual para $v$.
   - Fluxo: $q$ manda $1$ unidade para $u$ e $1$ unidade para $v$ (cabe perfeitamente porque $(n-1)\cdot \frac{1}{n-1} = 1$!). Logo é **viável em $(F_1)$**!
   - Porém, no corte $S = \{u, v\}$, a soma que entra de fora é $\bar{x}_{q,u} + \bar{x}_{q,v} = \frac{2}{n-1} < 1$ sempre que $n > 3$! Logo **viola $(F_2)$**!

> **Por que não usamos Fluxo Multimercadoria?** Uma formulação com uma mercadoria $f^k_p$ por destino $k \neq q$ tem exatamente a mesma relaxação forte de $(F_2)$, mas cria $O(nm)$ variáveis contínuas. Para $n = 500$ e $m = 5\,988$, isso dá $\sim 3 \times 10^6$ variáveis, impraticável em memória e tempo de PL. Por isso, adotamos $(F_1)$ como referência compacta e $(F_2)$ como comparação de qualidade de limitante!

---

## 3. Meta-heurística Simulated Annealing: Cada Escolha Explicada em Detalhes

### 3.1 Representação da Solução: Decomposição e Espaço Sempre Viável

Em vez de representar uma solução como o par completo $(F, I)$, representamos **apenas a arborescência $F$** através de um **vetor de pais** $\pi$:
- $\pi(q) = -1$ (a raiz não tem pai);
- Para cada escritório $j \neq q$, $\pi(j) \in \delta^-(j)$ é o **ID da permissão** de entrada escolhida para $j$ (guardamos o ID da permissão e não apenas o vértice pai, justamente para suportar permissões paralelas!).

**Por que NÃO codificar $I$ (as prensas) na busca?**
1. **Reduz drasticamente o espaço de busca:** se codificássemos $I$, cada arborescência teria até $2^{n-1}$ combinações binárias de prensas para explorar.
2. **Viabilidade garantida (zero penalidades):** qualquer vetor $\pi$ acíclico corresponde bijetivamente a uma arborescência geradora válida, e o decodificador sempre escolhe um conjunto $I \subseteq F$ respeitando $\sum_{p \in I} b_p \le B$. Assim, **toda solução visitada pelo SA é 100% viável**, dispensando funções de penalidade difíceis de calibrar.

### 3.2 Função Objetivo Aproximada $\tilde{f}(\pi)$ e o Decodificador Guloso de Prefixo

Para guiar o Simulated Annealing com velocidade, definimos:
$$\tilde{f}(\pi) = \sum_{j \neq q} c_{\pi(j)} - S_{\text{gul}}(\pi),$$
onde $S_{\text{gul}}(\pi)$ é a economia obtida pelo **decodificador guloso de prefixo**:
1. Todas as permissões ativas em $\pi$ com $b_p = 0$ são **sempre instaladas** (custo $0$ no orçamento e economia $s_p > 0$).
2. As permissões ativas com $0 < b_p \le B$ são ordenadas por ordem decrescente da razão eficiência/custo:
   $$\frac{s_p}{b_p}.$$
3. Percorremos essa ordem instalando as prensas até o **primeiro item que não cabe** no orçamento restante — chamado **item de quebra** (*break item*) — e **paramos imediatamente** (não pulamos o item de quebra para tentar encaixar itens menores atrás dele!).

#### Por que parar no item de quebra e qual é o erro garantido?
Há **duas razões fundamentais**:

1. **Garantia teórica de erro limitado:**  
   Pelo teorema clássico da **Mochila Fracionária (Dantzig)**, o valor ótimo da mochila 0-1 inteira $S^*(\pi)$ é menor ou igual ao ótimo da mochila fracionária $S_{\text{frac}}(\pi)$, que pega exatamente o mesmo prefixo do nosso guloso MAIS uma fração $\alpha \in [0, 1)$ do item de quebra $p_{\text{break}}$:
   $$S_{\text{gul}}(\pi) \le S^*(\pi) \le S_{\text{frac}}(\pi) = S_{\text{gul}}(\pi) + \alpha \cdot s_{p_{\text{break}}} < S_{\text{gul}}(\pi) + s_{p_{\text{break}}} \le S_{\text{gul}}(\pi) + \max_{p} s_p.$$
   Logo, o erro absoluto do aproximador $\tilde{f}(\pi)$ em relação ao custo exato $f^*(\pi)$ é **sempre limitado**:
   $$0 \le \tilde{f}(\pi) - f^*(\pi) = S^*(\pi) - S_{\text{gul}}(\pi) \le \max_{p: b_p \le B} s_p.$$

2. **Possibilita avaliação incremental em $O(\log m)$!**  
   Se você pulasse itens que não cabem, o conjunto de itens escolhidos dependeria de todas as lacunas de peso deixadas para trás — forçando uma varredura $O(n)$ a cada movimento. Como o guloso de prefixo depende apenas de uma **soma de prefixo** na ordenação fixa por $s_p/b_p$, conseguimos avaliá-lo em **$O(\log m)$** usando duas Árvores de Fenwick!

### 3.3 Avaliação Incremental em $O(\log m)$ com Duas Árvores de Fenwick (BITs)

Esta é a estrutura de dados estrela do trabalho (`FenwickPrefixGreedy` em `src/knapsack.hpp`). Veja como explicá-la com clareza cristalina:

**Pré-processamento (feito 1 única vez no início):**
- Pegamos todas as $K \le m$ permissões do grafo que têm $0 < b_p \le B$.
- Ordenamos essas $K$ permissões globalmente em ordem decrescente de $s_p / b_p$ (usando multiplicação cruzada inteira exata em `__int128`: `s_a * b_b > s_b * b_a`, evitando qualquer erro de arredondamento de ponto flutuante!).
- Cada permissão ganha uma posição fixa $\text{rank}[p] \in \{1, \dots, K\}$.

**Estado mantido durante toda a busca:**
- `total_c`: soma $\sum_{j \neq q} c_{\pi(j)}$ dos arcos ativos;
- `free_savings`: soma $\sum s_p$ dos arcos ativos com $b_p = 0$;
- `bit_b[1..K]`: Árvore de Fenwick (Binary Indexed Tree) contendo $b_p$ na posição $\text{rank}[p]$ se $p \in F$, e $0$ caso contrário;
- `bit_s[1..K]`: Árvore de Fenwick contendo $s_p$ na posição $\text{rank}[p]$ se $p \in F$, e $0$ caso contrário.

**O que acontece em uma troca de pai ($\pi(j)$ troca de $p_{\text{old}}$ para $p_{\text{new}}$)?**
1. **Desativar $p_{\text{old}}$:** subtrair $b_{p_{\text{old}}}$ em `bit_b[rank[p_old]]` e $s_{p_{\text{old}}}$ em `bit_s[rank[p_old]]` $\rightarrow$ **$O(\log m)$**.
2. **Ativar $p_{\text{new}}$:** somar $b_{p_{\text{new}}}$ em `bit_b[rank[p_new]]` e $s_{p_{\text{new}}}$ em `bit_s[rank[p_new]]` $\rightarrow$ **$O(\log m)$**.
3. **Achar o prefixo máximo que cabe em $B$ via *Binary Lifting* (descida na BIT):**  
   Em vez de fazer busca binária + consulta ($O(\log^2 m)$), aproveitamos a própria estrutura de potências de 2 da Fenwick! Começando em `pos = 0`, `acc_b = 0`, `acc_s = 0`, testamos passos `step` = maior potência de 2 $\le K$, dividindo por 2 a cada iteração:
   - Como `bit_b[pos + step]` armazena exatamente a soma do bloco `(pos, pos + step]`, perguntamos: `acc_b + bit_b[pos + step] <= B`?
   - Se **SIM**, avançamos `pos += step`, somamos `acc_b += bit_b[pos]` e **simultaneamente** somamos `acc_s += bit_s[pos]`!
   - Ao fim das $\lfloor \log_2 K \rfloor + 1$ iterações (para $m = 5988$, são apenas **13 iterações de um `for`!**), `pos` parou exatamente antes do item de quebra (pois todos os itens na BIT têm $b_p > 0$, então a soma de prefixo cresce estritamente em cada item ativo) e `free_savings + acc_s` é o valor **exato** de $S_{\text{gul}}(\pi')$!
4. Se o critério de Metropolis **rejeitar** o movimento, desfazemos os passos 1 e 2 em $O(\log m)$!

#### Exemplo numérico rápido (para desenhar no quadro!)
Suponha $B = 10$ e ordenação global de $K = 4$ arcos por $s/b$:
- Rank 1: $(b=4, s=40)$ — **ativo**
- Rank 2: $(b=3, s=24)$ — inativo (0 na BIT)
- Rank 3: $(b=5, s=35)$ — **ativo**
- Rank 4: $(b=2, s=10)$ — **ativo**

Somas de prefixo de `bit_b`: `[4, 4, 9, 11]`.
Descida com `step = 4, 2, 1`:
- `step = 4`: `bit_b[4] = 11 > 10` $\rightarrow$ não pula (`pos=0`).
- `step = 2`: `bit_b[2] = 4 <= 10` $\rightarrow$ pula! `pos=2, acc_b=4, acc_s=40`.
- `step = 1`: `acc_b + bit_b[3] = 4 + 5 = 9 <= 10` $\rightarrow$ pula! `pos=3, acc_b=9, acc_s=40+35=75`.
Resultado: $S_{\text{gul}} = 75$ (pegou ranks 1 e 3; parou antes do rank 4 que faria $9+2=11 > 10$). Tudo em 3 testes!

### 3.4 Arquivo Elite ($E = 20$), DP Exata e Discrepância de Ordenação

Como $\tilde{f}(\pi)$ é uma aproximação, pode acontecer de uma arborescência $\pi_A$ ter $\tilde{f}(\pi_A) > \tilde{f}(\pi_B)$, mas quando resolvemos a mochila exatamente por DP, $f^*(\pi_A) < f^*(\pi_B)$!

Para não perder a verdadeira melhor solução:
- Mantemos um **Arquivo Elite** com as $E = 20$ arborescências **distintas** de menor $\tilde{f}$ encontradas até o momento (sem duplicatas, verificadas por hash FNV-1a + comparação do vetor $\pi$).
- Ao final de cada nível de temperatura (ou a cada `exact_period` níveis), cada entrada ainda não avaliada do arquivo tem sua mochila resolvida **exatamente por Programação Dinâmica (DP)**:
  - Vetor unidimensional `dp[0..B]` de inteiros de 64 bits ($\approx 0,64$ MB para $B = 80\,988$, ou $0,32$ MB em 32 bits).
  - Para cada arco ativo $(b_p, s_p)$ com $0 < b_p \le B$, iteramos a capacidade $w$ em **ordem decrescente** de $B$ até $b_p$:
    $$\text{dp}[w] \leftarrow \max(\text{dp}[w], \; \text{dp}[w - b_p] + s_p).$$
    *(Por que ordem decrescente? Para garantir que cada prensa seja usada no máximo **uma vez** — mochila 0-1 — pois $\text{dp}[w - b_p]$ ainda guarda o valor da iteração anterior!)*
  - Complexidade: $O((n - 1) B) \le 499 \times 80\,988 \approx 4 \times 10^7$ operações elementares $\approx$ poucos milissegundos em C++ `-O2`.
- A **solução incumbente** é sempre a de **menor custo exato** já avaliada — e é ela que é impressa ao final.
- No encerramento, reconstruímos o conjunto exato $I$ da incumbente final usando uma tabela compacta de bits (`uint64_t` bitset, $\le 5$ MB no pior caso) em `build_exact_solution`.
- Também medimos e reportamos a **discrepância de ordenação** no arquivo elite: rank da melhor solução exata na lista ordenada por $\tilde{f}$, número de inversões de pares e coeficiente $\tau$ de Kendall!

> **Lição real de engenharia (ótima para contar na defesa!):** durante nossos testes automatizados, o verificador independente detectou um bug sutil numa tentativa inicial de otimizar a reconstrução da DP usando um limite parcial `cur_lim` durante o backtracking (onde `rem_w` podia cair acima do `cur_lim` da linha anterior). O verificador acusou imediatamente `cost mismatch` em `n=300`, corrigimos o laço de reconstrução para iterar sobre todo `[0, B]` e adicionamos um teste unitário dedicado. Isso demonstra na prática o valor do verificador independente exigido na proposta!

### 3.5 Solução Inicial: BFS + Chu–Liu/Edmonds + Perturbação

1. **Verificação prévia de viabilidade:** uma busca em largura (BFS) a partir de $q$ verifica em $O(n + m)$ se todos os $n$ escritórios são alcançáveis. Se algum escritório não for alcançável, o algoritmo encerra reportando `INFEASIBLE`.
2. **Construção 0 (referência):** aplica o algoritmo de **Chu–Liu/Edmonds** com pesos $c_p$, obtendo a arborescência geradora mínima sem prensas.
   - **Como funciona Chu–Liu/Edmonds (em 4 passos):**
     1. Para cada $v \neq q$, escolha o arco de entrada de menor peso `best_in[v]`.
     2. Se esses $n-1$ arcos não formam ciclos dirigidos, eles já são a arborescência mínima!
     3. Se houver ciclos dirigidos, contraia cada ciclo $C$ em um único super-vértice. Todo arco externo $(u, v)$ entrando em $v \in C$ ganha custo reduzido $w'(u, v) = w(u, v) - w(\text{best\_in}[v])$, que mede exatamente o custo líquido de entrar em $C$ por $(u, v)$ e descartar o arco interno `best_in[v]` para quebrar o ciclo.
     4. Resolva recursivamente no grafo contraído e expanda os ciclos: para cada ciclo $C$, substitua o arco `best_in[v*]` do vértice $v^* \in C$ onde entrou o arco externo escolhido, mantendo os demais arcos do ciclo.
3. **Construção 1 (diversificação das réplicas):** aplica Chu–Liu/Edmonds a custos perturbados multiplicativamente:
   $$c'_p = \lceil c_p (1 + \varepsilon_p) \rceil, \qquad \varepsilon_p \sim \text{Uniforme}[-\delta, \delta], \quad \delta = 0,2.$$
   **Por que perturbação multiplicativa com $\delta < 1$?** Porque $1 + \varepsilon_p \ge 0,8 > 0$, logo os custos continuam positivos e nenhum arco some do grafo (o suporte não muda), preservando a garantia de encontrar uma arborescência válida sempre que existir!

### 3.6 Vizinhança (Troca de Pai) e a Simetria da Proposta (Metropolis sem Hastings!)

**Movimento:** escolher um escritório $j \neq q$ e trocar seu arco de entrada $\pi(j)$ por outro arco $p = (i, j) \in \delta^-(j)$.

**Condição de validade (aciclicidade):** a troca cria um ciclo dirigido se e somente se $i$ for descendente de $j$ na arborescência atual (ou $i = j$). Verificamos isso subindo a partir de $i$ seguindo os pais ($u \leftarrow t(\pi(u))$) em tempo $O(\text{altura da arborescência})$, parando assim que encontramos $j$ (inválido!) ou $q$ (válido!).

**Por que essa única vizinhança é conectada (alcança qualquer arborescência a partir de qualquer outra)?**  
Se você quer transformar qualquer arborescência atual $\pi$ em qualquer arborescência alvo $\pi^*$, basta visitar os vértices $j \neq q$ em ordem crescente de profundidade na árvore alvo $\pi^*$ (BFS a partir de $q$ em $\pi^*$). Quando chegamos em $j$, seu pai alvo $i^* = t(\pi^*(j))$ já tem todo o seu caminho até $q$ igual ao de $\pi^*$ — logo $i^*$ não pode ser descendente de $j$! Portanto podemos trocar $\pi(j) \leftarrow \pi^*(j)$ validamente. Em no máximo $n - 1$ movimentos válidos, qualquer solução alcança qualquer outra!

**O detalhe mais sofisticado da proposta — Regra de Sorteio Simétrica:**
- Sorteia-se uniformemente $j \in E \setminus \{q\}$ (probabilidade $\frac{1}{n-1}$).
- Em seguida, sorteia-se uniformemente $p \in \delta^-(j)$ entre **todos** os arcos de entrada de $j$ (incluindo o arco atual e arcos que criariam ciclos!), com probabilidade $\frac{1}{d^-(j)}$.
- Se $p = \pi(j)$ ou se $p$ criar ciclo, **não re-sorteamos**: contamos a iteração como um salto sem movimento!

**Por que fazer isso em vez de renormalizar apenas sobre movimentos válidos?**  
No critério de **Metropolis–Hastings**, para que a cadeia de Markov tenha a distribuição estacionária de Boltzmann $\propto e^{-\tilde{f}(\pi)/T}$ (balanço detalhado), a probabilidade de aceitação para $\Delta > 0$ é:
$$\alpha(\pi \to \pi') = \min\left(1, \; e^{-\Delta / T} \cdot \frac{q(\pi' \to \pi)}{q(\pi \to \pi')}\right).$$
- Se você renormalizasse o sorteio apenas sobre os vizinhos válidos $N(\pi)$, então $q(\pi \to \pi') = \frac{1}{|N(\pi)|}$ e $q(\pi' \to \pi) = \frac{1}{|N(\pi')|}$. Como $|N(\pi)| \neq |N(\pi')|$ (o número de ciclos bloqueados muda com a forma da árvore!), a proposta deixaria de ser simétrica e você precisaria calcular $|N(\pi')|$ a cada passo (muito caro!) ou violaria o balanço detalhado.
- Com a nossa regra (sem renormalização), a probabilidade de propor a troca $\pi \to \pi'$ (mudando $\pi(j)$ de $p_1$ para $p_2$) e a probabilidade de propor a troca inversa $\pi' \to \pi$ (mudando $\pi'(j)$ de $p_2$ para $p_1$) são **exatamente iguais**:
  $$q(\pi \to \pi') = \frac{1}{(n - 1)\,d^-(j)} = q(\pi' \to \pi),$$
  pois o grau de entrada $d^-(j)$ no grafo original **não depende da solução corrente**! Logo a razão $q(\pi'\to\pi)/q(\pi\to\pi') = 1$ cancela e aplicamos o critério puro de Metropolis $e^{-\Delta/T}$ com rigor matemático total!

### 3.7 Esquema de Resfriamento, Calibração de $T_0$, Parada e Reaquecimento

Seguimos o esquema clássico de dois laços encadeados (**Algoritmo 10.6**):
- **Laço interno:** $I = \kappa(n - 1)$ saltos (proporcional ao tamanho da vizinhança, com $\kappa \in \{20, 50, 100\}$).
- **Laço externo:** resfriamento geométrico $T \leftarrow rT$, com $r \in \{0{,}95;\; 0{,}98;\; 0{,}99\}$.
- **Calibração automática de $T_0$:**  
  Fixamos a probabilidade alvo $p_i = 0{,}9$ de aceitar movimentos de piora no início. Primeiro amostramos $I_{\text{cal}} = 1000$ saltos para estimar a piora média $\bar{\Delta}^+$ e obtemos o chute inicial:
  $$e^{-\bar{\Delta}^+/T} = p_i \iff T \approx -\frac{\bar{\Delta}^+}{\ln p_i}.$$
  Em seguida rodamos sondas rápidas de 1 nível ($I_{\text{cal}} = 1000$ saltos), dobrando ou dividindo $T$ por $2$ até enquadrar $p_i$, e refinamos por bisseção até a taxa cair em $p_i \pm 0{,}02$ (ou até 20 ajustes). Isso torna $T_0$ **independente da escala de custos** de cada instância!
- **Temperatura final (critério de congelamento):**  
  Ao fim de cada nível, medimos a taxa de aceitação observada. Se ficar abaixo de $p_f \in \{0{,}01;\; 0{,}02;\; 0{,}05\}$ sem que haja nova melhor solução no nível, incrementamos um contador; sempre que uma nova melhor solução é encontrada, zeramos o contador. Quando o contador atinge $5$, o sistema é considerado **esfriado**.
- **Reaquecimento (variante isolada):**  
  Na versão de referência (`--reheat 0`), esfriou $\Rightarrow$ termina. Na variante (`--reheat 1`), ao esfriar, reiniciamos a busca a partir da incumbente exata com $T \leftarrow 0{,}5\,T_0$ e contador zerado, até no máximo $5$ reinícios. Como as duas versões compartilham o mesmo orçamento de tempo e as mesmas sementes, podemos isolar estatisticamente o efeito do reaquecimento.
- **Critério primário de parada:** limite de tempo global (`--time 300`).

---

## 4. Mapa Completo do Código Implementado

| Arquivo | Linguagem | Responsabilidade Principal | Correspondência nos PDFs |
| :--- | :---: | :--- | :--- |
| `src/ioad_io.hpp` | C++17 | Leitura/escrita de instâncias e soluções (suporta permissões paralelas e auto-detecta base 0 ou 1) | Multidígrafo $P$ (`formulacao`, p. 1) e CLI/E-S (`proposta`, p. 3) |
| `src/edmonds.hpp` | C++17 | `check_reachability` (BFS) + `chu_liu_edmonds` recursivo com contração e expansão de ciclos para multidígrafos | Solução inicial (`proposta`, p. 2) |
| `src/knapsack.hpp` | C++17 | `FenwickPrefixGreedy` ($O(\log m)$ com duas BITs e *binary lifting*), `solve_exact_cost_dp` ($O((n-1)B)$, 1D) e `build_exact_solution` (reconstrução com bitset) | Avaliação incremental + DP exata (`proposta`, p. 1–2) |
| `src/sa_ioad.cpp` | C++17 | `EliteArchive`, `calibrate_initial_temperature`, `creates_cycle`, `run_simulated_annealing` (laços duplos, proposta simétrica, resfriamento, reaquecimento, discrepância de ranking e exportação JSON) | Esquema completo do SA (`proposta`, p. 1–3) |
| `src/verifier.cpp` | C++17 | Verificador 100% independente: testa arborescência, $I \subseteq F$, orçamento $\le B$ e recalcula custo do zero | Verificador independente (`proposta`, p. 3) |
| `tests/test_components.cpp` | C++17 | Testes unitários: Chu–Liu/Edmonds vs força bruta, Fenwick vs guloso referência (15k+ trocas), DP vs $2^{n-1}$ subconjuntos e reconstrução grande | Garantia de corretude dos componentes |
| `scripts/solve_milp.py` | Python (SciPy/HiGHS) | Pré-processamento completo + MILP $(F_1)$ fortalecido + relaxação LP de $(F_2)$ por separação de cortes dirigidos (Dinic) | Formulações $(F_1)$ e $(F_2)$ (`formulacao`, p. 1–3) |
| `scripts/gen_instances.py` | Python | Gera instâncias sintéticas realistas com conflito entre $c_p$ e $s_p/b_p$ (de $n=15$ até $n=500, m=5988$) | Dimensões de `ioad01`–`ioad12` |
| `scripts/run_experiments.py` | Python | Orquestra MILP $(F_1)$, LP $(F_2)$, réplicas de SA ref vs SA reheat, valida tudo com `verifier.exe` e gera `results/summary.csv` | Protocolo de avaliação experimental (`proposta`, p. 3) |

---

## 5. Validação Experimental e Resultados Observados

Para validar integralmente o código implementado antes de rodar nas instâncias oficiais `ioad01`–`ioad12`, executamos a suíte completa de testes unitários (`.\build\test_components.exe`) e o pipeline experimental (`scripts/run_experiments.py`) sobre 7 instâncias sintéticas cobrindo de $n = 15$ até $n = 500, m = 5\,988$ (mesma escala da maior instância do trabalho), com $3$ réplicas por variante, limite de $8\,\text{s}$ para o SA e $15\,\text{s}$ para o MILP $(F_1)$ (HiGHS), verificando **100% das soluções** (MILP e SA) com o verificador independente `verifier.exe`.

### 5.1 Testes Unitários Executados (`tests/test_components.cpp`)
- `test_edmonds_nested_cycles`: passou (ótimo $= 80$ em dígrafo com ciclos aninhados e arcos paralelos).
- `test_edmonds_vs_bruteforce_small`: passou (15 multidígrafos aleatórios comparados com enumeração exaustiva de todas as arborescências).
- `test_fenwick_vs_bruteforce_greedy`: passou (**15.216 trocas de arco válidas** consecutivas idênticas bit a bit ao guloso de prefixo referência, incluindo $b_p = 0$ e $b_p > B$).
- `test_knapsack_dp_vs_bruteforce`: passou (15 instâncias comparando DP exata, reconstrução e limitante de erro $0 \le \tilde{f} - f^* \le \max s_p$ contra busca exaustiva $2^{n-1}$).
- `test_knapsack_reconstruction_large`: passou (5 instâncias $n = 200, B = 8\,000$ com recálculo independente de custo e orçamento).

### 5.2 Tabela Comparativa: MILP $(F_1)$, Relaxação LP $(F_2)$, SA Referência e SA Reaquecimento

| Instância | $n$ | $m$ | $B$ | $z_{\text{LP}}(F_1)$ | $z_{\text{LP}}(F_2)$ | MILP $(F_1)$ | Inicial (CLE) | SA Ref (melhor / média $\pm$ dp) | SA Reheat (melhor / média $\pm$ dp) | Desvio p/ BKV | $\tau$ Kendall | Discrep. Rank |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | :---: | ---: | ---: | :---: |
| `synth_small_15` | 15 | 84 | 1 076 | 2 404,74 | **2 415,85** (+11,10) | **2 457** | 2 631 | **2 457** / 2 457,0 $\pm$ 0,0 | **2 457** / 2 457,0 $\pm$ 0,0 | **0,000%** | 0,773 | 0/3 |
| `synth_small_25` | 25 | 144 | 2 141 | 3 672,25 | **3 771,38** (+99,12) | **3 801** | 4 497 | **3 801** / 3 801,0 $\pm$ 0,0 | **3 801** / 3 801,0 $\pm$ 0,0 | **0,000%** | 0,834 | 0/3 |
| `synth_small_40` | 40 | 312 | 3 215 | 5 780,27 | **5 812,64** (+32,37) | **5 825** | 6 806 | **5 825** / 5 831,0 $\pm$ 7,2 | **5 825** / **5 826,3 $\pm$ 2,3** | **0,000%** | 0,942 | 0/3 |
| `synth_med_100` | 100 | 594 | 8 387 | 13 909,67 | — | **13 929** | 15 942 | 13 933 / 13 956,0 $\pm$ 33,2 | 13 933 / **13 942,0 $\pm$ 14,7** | **0,029%** | 0,659 | **2/3** |
| `synth_med_200` | 200 | 1 592 | 16 842 | 27 612,65 | — | **27 628** | 32 095 | 27 739 / 27 789,0 $\pm$ 44,2 | 27 739 / **27 765,0 $\pm$ 22,6** | **0,402%** | 0,679 | 0/3 |
| `synth_large_300` | 300 | 2 990 | 25 809 | 36 906,34 | — | **36 992** | 43 545 | 37 164 / 37 239,0 $\pm$ 111,4 | **37 141** / **37 163,7 $\pm$ 22,5** | **0,403%** | 0,862 | **2/3** |
| `synth_large_500` | 500 | 5 988 | 42 253 | 58 145,49 | — | **58 157** | 69 387 | 60 344 / 60 567,0 $\pm$ 256,3 | 60 344 / 60 634,7 $\pm$ 333,7 | 3,761%* | 0,689 | **2/3** |

*\*Nota: em `synth_large_500`, o teste rápido usou limite de apenas 8 s (atingido antes de o SA completar o resfriamento), enquanto o orçamento experimental oficial proposto é de 300 s.*

### 5.3 Quatro Evidências Empíricas que Confirmam Exatamente a Teoria dos PDFs

1. **Dominância estrita de $(F_2)$ sobre $(F_1)$ comprovada numericamente:** em `synth_small_25`, 21 cortes dirigidos elevaram o limitante linear de $3\,672{,}25$ para $3\,771{,}38$ (**+99,12**, fechando **77% do gap de integralidade** de $(F_1)$!); em `synth_small_40`, 15 cortes fecharam **72% do gap**.
2. **Qualidade do SA e ganho expressivo sobre Chu–Liu/Edmonds:** nas instâncias até $n = 40$, o SA atingiu o **ótimo global provado** em menos de $0{,}1\,\text{s}$. Em $n = 100, 200, 300$, derrubou o custo inicial em **13% a 15%**, chegando a **0,029%–0,403%** do ótimo em poucos segundos.
3. **Necessidade prática do Arquivo Elite + DP exata:** nas instâncias maiores ($n = 100, 300, 500$), em **2 de cada 3 réplicas** (`Discrep. Rank = 2/3`), a solução de menor custo exato **não** era a 1ª colocada segundo $\tilde{f}$ ($\tau$ de Kendall entre $0{,}61$ e $0{,}89$). Isso comprova empiricamente a hipótese central da proposta: guiar por $\tilde{f}$ e decidir pela DP exata no arquivo elite evita perder soluções superiores!
4. **Efeito isolado do reaquecimento:** em todas as instâncias que tiveram tempo para esfriar (`n = 40, 100, 200, 300`), a variante com reaquecimento reduziu tanto a **média** quanto o **desvio-padrão** entre réplicas (em `n = 300`, reduziu o desvio-padrão de $111{,}4$ para $22{,}5$ e melhorou o melhor custo encontrado!).

---

## 6. Como Explicar o Trabalho na Apresentação Oral (Roteiro + 12 Perguntas da Banca)

### 6.1 Roteiro sugerido para uma apresentação de 8–10 minutos

1. **Abertura e Problema (1 min):**
   - Explique o IOAD em 1 frase: *"Precisamos conectar todos os $n$ escritórios a partir do Arquivo Imperial $q$ via uma arborescência geradora, decidindo simultaneamente em quais arcos investir o orçamento $B$ de prensas para reduzir custos."*
   - Destaque imediatamente os **dois extremos polinomiais** ($B=0$ e $B=\infty$, ambos Chu–Liu/Edmonds) para mostrar *onde exatamente* mora a complexidade NP-difícil (no acoplamento arborescência $\times$ mochila).

2. **Formulações Matemáticas (2 min):**
   - Mostre o truque de linearização da função objetivo ($\sum c_p x_p - \sum s_p y_p$).
   - Explique $(F_1)$ em 3 blocos: grau de entrada, fluxo de 1 mercadoria (e por que elimina ciclos desconexos) e mochila + acoplamento $y_p \le x_p$.
   - Cite rapidamente o pré-processamento ($b_p = 0$, $b_p > B$, dominância paralela, capacidade $n-2$).
   - Destaque o resultado teórico mais elegante: $(F_2)$ (cortes dirigidos) domina **estritamente** $(F_1)$ na relaxação linear (dê a intuição do contraexemplo dos dois vértices $u, v$ que se alimentam em ciclo fracionário!).

3. **Arquitetura do Simulated Annealing (3 min):**
   - **Representação:** apenas o vetor de pais $\pi$ (sempre viável, sem penalidades).
   - **Avaliação rápida:** explique o **guloso de prefixo** + **duas árvores de Fenwick**, enfatizando que parar no item de quebra garante erro $\le \max s_p$ e reduz o custo da avaliação de $O(n \log n)$ para **$O(\log m)$**!
   - **Precisão exata:** explique o **Arquivo Elite** ($E=20$) avaliado por **DP exata** ao fim de cada nível de temperatura — a busca é guiada por $\tilde{f}$, mas a decisão final é sempre pelo custo exato!
   - **Vizinhança e rigor probabilístico:** troca de pai com teste de ciclo em $O(\text{altura})$ e sorteio sem renormalização para manter **proposta simétrica** $1/((n-1)d^-(j))$ (Metropolis sem correção de Hastings).

4. **Calibração, Reaquecimento e Engenharia (1,5 min):**
   - Solução inicial por Chu–Liu/Edmonds (+ perturbação multiplicativa $\delta=0,2$ para diversificar réplicas).
   - Calibração automática de $T_0$ ($p_i = 0,9$, bisseção) e parada por taxa de aceitação ($p_f$, contador 5) + comparação controlada da variante com reaquecimento.
   - Implementação limpa em C++17 `-O2` sem dependências externas + verificador independente.

5. **Resultados e Conclusões (1,5 min):**
   - Mostre a tabela comparativa (SA vs MILP $(F_1)$ vs $(F_2)$ LP), o ganho sobre a solução inicial de Chu–Liu/Edmonds, a discrepância medida entre $\tilde{f}$ e o custo exato (justificando empiricamente o arquivo elite!) e o efeito do reaquecimento.

---

### 6.2 12 Perguntas Difíceis da Banca (e como responder com segurança!)

**1. "Por que usar o guloso de prefixo em vez do guloso padrão da mochila (que pula itens que não cabem e tenta encaixar itens menores atrás)?"**
> **Resposta:** Porque o guloso que pula itens depende da sequência exata de folgas residuais, o que exige uma varredura $O(n)$ a cada movimento do SA. Já o guloso de prefixo depende apenas de uma soma de prefixo na ordem fixa por $s_p/b_p$, permitindo atualização e consulta em **$O(\log m)$** com duas árvores de Fenwick. Além disso, ele possui um limitante de erro rigoroso e conhecido: a diferença para o ótimo da mochila nunca passa de $\max_p s_p$. E o arquivo elite avaliado por DP corrige eventuais inversões de ordenação.

**2. "Como vocês garantem que a avaliação aproximada $\tilde{f}$ não devolve uma solução subótima na mochila ao final?"**
> **Resposta:** A função $\tilde{f}$ **nunca** decide a solução final. Ela apenas guia a cadeia de Markov e alimenta um arquivo elite com as $E=20$ melhores arborescências distintas. Ao fim de cada nível de temperatura, todas as entradas novas do arquivo têm sua mochila resolvida **exatamente por Programação Dinâmica**, e a incumbente impressa ao final é sempre a de menor custo exato.

**3. "Se um sorteio de vizinho escolhe o próprio arco atual ou cria ciclo, por que não sortear de novo até achar um vizinho válido?"**
> **Resposta:** Porque sortear apenas entre vizinhos válidos faria a probabilidade de proposta ser $1/|N(\pi)|$, onde $|N(\pi)|$ varia conforme a topologia da arborescência atual. Assim $q(\pi \to \pi') \neq q(\pi' \to \pi)$ e o critério de Metropolis simples violaria o balanço detalhado (exigindo calcular $|N(\pi')|$ para a correção de Hastings). Contando saltos inválidos sem renormalizar, $q(\pi \to \pi') = q(\pi' \to \pi) = \frac{1}{(n-1)d^-(j)}$, preservando a simetria exata sem custo computacional extra.

**4. "Uma única vizinhança (troca de pai) consegue realmente explorar todo o espaço de soluções?"**
> **Resposta:** Sim! Ela é **irredutível/conectada**: dada qualquer arborescência atual e qualquer arborescência alvo, percorrendo os vértices em ordem BFS da árvore alvo e trocando o pai de cada vértice para o pai alvo, nunca formamos ciclo e chegamos em no máximo $n-1$ passos. Além disso, trocar o pai de um vértice próximo à raiz realoca toda a sua subárvore de uma só vez, proporcionando saltos estruturais amplos.

**5. "Como vocês evitam erro de ponto flutuante ao ordenar os arcos por $s_p/b_p$?"**
> **Resposta:** Não fazemos divisão em `double`. Comparamos duas razões $s_a/b_a > s_b/b_b$ via multiplicação cruzada inteira exata $s_a \cdot b_b > s_b \cdot b_a$ usando inteiros de 128 bits (`__int128`), o que elimina totalmente risco de *overflow* e imprecisão numérica.

**6. "O que acontece na árvore de Fenwick se existirem arcos com $b_p = 0$ ou $b_p > B$?"**
> **Resposta:** Arcos com $b_p = 0$ nunca competem por orçamento e sempre dão economia positiva $s_p > 0$; eles ficam fora das BITs e são mantidos numa variável escalar `free_savings` em $O(1)$. Arcos com $b_p > B$ jamais podem receber prensa em nenhuma solução viável, então também ficam fora das BITs (participam apenas de `total_c`). Com isso, todos os arcos ativos dentro da `bit_b` têm peso estritamente positivo $b_p > 0$, garantindo que a soma de prefixo cresça estritamente em cada item ativo e que a descida binária pare exatamente antes do item de quebra.

**7. "Qual é a complexidade da DP exata e o que aconteceria se $B$ fosse $10^9$?"**
> **Resposta:** A DP da mochila 0-1 é pseudopolinomial, com tempo $O((n-1)B)$ e memória $O(B)$. Nas instâncias do trabalho ($n \le 500$, $B \le 80\,988$), isso dá no máximo $4 \times 10^7$ operações e $< 1$ MB, rodando em dezenas de milissegundos. Se $B$ fosse $10^9$, a DP por capacidade ficaria inviável; teríamos então de trocar para *branch-and-bound* (ex. algoritmo Combo/Martello–Toth) ou DP indexada pelo lucro (se $\sum s_p$ fosse pequeno) ou MIP.

**8. "Por que a relaxação linear de $(F_2)$ é estritamente mais forte que a de $(F_1)$?"**
> **Resposta:** Em $(F_1)$, a restrição big-M de capacidade $f_p \le (n-1)x_p$ permite enviar $1$ unidade de fluxo pagando apenas $x_p = 1/(n-1)$ no arco. Assim, dois vértices $u, v$ podem receber $1/(n-1)$ da raiz e completar seu grau de entrada $1$ enviando $1 - 1/(n-1)$ um para o outro em um "ciclo fracionário". O corte dirigido $S = \{u, v\}$ em $(F_2)$ proíbe isso porque exige $\sum_{p \in \delta^-(S)} x_p \ge 1$, enquanto a solução de $(F_1)$ tem apenas $2/(n-1) < 1$ para $n > 3$.

**9. "Por que não usar a formulação de fluxo multimercadoria se ela tem a mesma força de $(F_2)$ e é polinomial em tamanho?"**
> **Resposta:** Porque ela precisa de uma variável contínua $f_p^k$ para cada arco $p$ e cada escritório de destino $k \neq q$, totalizando $O(nm)$ variáveis. Na maior instância ($n = 500, m = 5\,988$), isso gera quase $3$ milhões de variáveis contínuas — o que estoura o tempo e a memória de um solver MILP antes mesmo de começar o *branch-and-bound*.

**10. "Por que usar perturbação multiplicativa $\lceil c_p(1 + \varepsilon_p)\rceil$ com $\delta = 0,2$ na inicialização em vez de perturbação aditiva?"**
> **Resposta:** Primeiro, porque a perturbação multiplicativa respeita a escala de cada arco (um arco de custo $10$ varia $\pm 2$, um de custo $1000$ varia $\pm 200$). Segundo, como $\delta = 0,2 < 1$, o fator $1 + \varepsilon_p \ge 0,8$ mantém todos os custos positivos e preserva exatamente o conjunto de arcos do grafo, garantindo que Chu–Liu/Edmonds sempre devolva uma arborescência viável quando o problema tem solução.

**11. "Por que calibrar $T_0$ pela taxa de aceitação alvo $p_i = 0,9$ em vez de fixar um número como $T_0 = 1000$?"**
> **Resposta:** Porque um $T_0$ fixo depende da escala numérica dos custos $c_p$ e $s_p$. Se uma instância tiver custos na casa dos milhares e outra na casa das dezenas, $T_0 = 1000$ seria frio demais para uma e um passeio aleatório infinito para a outra. Calibrar a partir de $T \approx -\bar{\Delta}^+/\ln p_i$ seguido de bisseção torna o algoritmo **invariante à escala** da instância.

**12. "Na formulação $(F_1)$, por que vocês conseguiram reduzir a capacidade de $f_p$ para $(n-2)x_p$ nos arcos que não saem da raiz?"**
> **Resposta:** Porque o fluxo total emitido por $q$ é $n - 1$, e cada escritório $u \neq q$ consome exatamente $1$ unidade de fluxo para si mesmo. Logo, quando o fluxo chega em qualquer vértice $u \neq q$, pelo menos $1$ unidade fica retida em $u$, sobrando no máximo $n - 2$ unidades para seguir por qualquer arco que saia de $u$. Isso reduz o fator big-M de $n-1$ para $n-2$ sem eliminar nenhuma solução inteira válida.
