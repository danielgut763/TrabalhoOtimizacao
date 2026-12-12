# Explicando o Trabalho do Escritório Imperial como se você tivesse 12 anos!

> **Resumo em uma frase:** Imagine um jogo de estratégia onde você precisa entregar um documento mágico do castelo para todas as cidades do império gastando o mínimo de moedas possível — e ainda tem um dinheiro limitado para comprar **máquinas mágicas de desconto**!

---

## Capítulo 1: Qual é a história do jogo? (O Problema IOAD)

![Mapa do Escritório Imperial](imagens/01_problema_imperio.jpg)

Imagine um império com vários escritórios espalhados pelo mapa (no trabalho, de **100 até 500 escritórios**).

1. **O Castelo (Arquivo Imperial `q`):** É o único lugar que tem o **documento original**.
2. **Os outros escritórios:** Todos os outros precisam receber **exatamente uma cópia autêntica** que veio (direta ou indiretamente) do Castelo.
3. **As estradas (Permissões):** Existem caminhos de mão única de um escritório para outro (como setas no mapa). Às vezes existem até **duas estradas diferentes** ligando o mesmo par de escritórios (como uma estrada de terra e uma estrada pavimentada)!
4. **Regra número 1 — Sem ciclos (Sem "rodar em círculos")!**  
   Cada escritório (menos o Castelo) recebe **exatamente uma seta chegando nele**, e seguindo as setas de volta você TEM que conseguir chegar no Castelo.
   - Olhe o quadradinho vermelho na imagem acima: se o escritório A manda cópia para B e B manda cópia para A, os dois ficam copiando um do outro... mas **nenhum deles recebeu o documento do Castelo**! Isso é um **ciclo proibido**.
   - Quando todo mundo está ligado ao Castelo sem ciclos, o desenho parece uma **árvore de cabeça para baixo** (a raiz é o Castelo lá em cima e os galhos descem para os escritórios). Na matemática, o nome chique disso é **arborescência geradora**.

### E onde entram as Prensas Encantadas?

Cada estrada que você escolher usar cobra um pedágio normal em moedas (chamado $c_p$, por exemplo **4 moedas**).

Mas existe um truque legal: você pode comprar e instalar uma **Prensa Encantada** nessa estrada!
- Se você instalar a prensa, o pedágio cai para um valor mais barato (chamado $\hat{c}_p$, por exemplo **1 moeda**). Ou seja, você **economiza 3 moedas** ($s_p = 4 - 1 = 3$)!
- **O problema:** cada prensa custa um preço de instalação ($b_p$) e você só tem um saquinho de dinheiro com um **Orçamento $B$** limitado. Não dá para comprar prensa para todas as estradas!

### Por que esse quebra-cabeça é tão difícil?

Olhe que coisa interessante:
- **Se você tivesse ZERO moedas no orçamento ($B = 0$):** você não compraria prensa nenhuma. Era só achar a árvore de estradas mais barata possível. Existe um algoritmo famoso e super rápido chamado **Chu–Liu/Edmonds** que resolve isso rapidinho!
- **Se você tivesse dinheiro INFINITO ($B = \infty$):** você compraria prensa em TODAS as estradas usadas. Era só usar o mesmo algoritmo **Chu–Liu/Edmonds** com os preços com desconto!
- **O pesadelo mora no MEIO!** Quando seu orçamento $B$ só dá para comprar *algumas* prensas, uma estrada que parecia **cara** sem prensa pode virar a **mais barata de todas** se você colocar uma prensa nela — mas comprar essa prensa tira dinheiro de outra estrada! Você precisa escolher **a árvore de estradas E as prensas ao mesmo tempo**.

---

## Capítulo 2: Como ensinar um computador a resolver isso de jeito EXATO? (Modelos $F_1$ e $F_2$)

Antes de criar nossa estratégia esperta (Simulated Annealing), nós escrevemos o problema como **equações matemáticas** para um programa resolvedor exato (*MILP*) tentar achar a resposta 100% perfeita e servir de régua de comparação.

Para cada estrada $p$, criamos dois botões de liga/desliga (0 = NÃO, 1 = SIM):
- $x_p \in \{0, 1\}$: *"Vou usar essa estrada na minha árvore?"*
- $y_p \in \{0, 1\}$: *"Vou comprar uma prensa para essa estrada?"* (Só pode ser 1 se $x_p = 1$, pois ninguém compra prensa para uma estrada que nem vai usar!)

A conta do preço total fica super limpa:
$$\text{Custo Total} = (\text{soma do preço cheio das estradas usadas}) - (\text{soma dos descontos das prensas compradas}).$$

Mas como impedir o computador de trapacear criando aqueles **ciclos desconectados do Castelo**? A gente estudou **dois jeitos geniais** de fazer isso:

![Comparação entre Modelo F1 (Canos de Água) e Modelo F2 (Cerca de Segurança)](imagens/03_fluxo_vs_cortes.jpg)

### Jeito 1 — Modelo $(F_1)$: O Truque dos Canos de Água (Fluxo)
Imagine que o Castelo `q` é uma **caixa d'água**!
- Se existem 4 casas (escritórios) fora do Castelo, a caixa d'água solta exatamente **4 gotas de água**.
- A água **só pode passar pelos canos das estradas que você ligou** ($x_p = 1$).
- Cada casa **bebe exatamente 1 gota** e deixa o resto passar adiante.
- **Resultado mágico:** Olhe o cantinho inferior esquerdo da imagem! Duas casas ligadas só entre si em um círculo **não têm água vindo da caixa d'água** — então ficam secas e são automaticamente proibidas!

Esse modelo é pequenininho (fácil de mandar direto para o computador resolver), por isso usamos $(F_1)$ como nosso modelo oficial de referência.

### Jeito 2 — Modelo $(F_2)$: O Truque da Cerca de Segurança (Cortes Dirigidos)
Agora imagine outro jeito de proibir ilhas isoladas:
- Pegue uma **cerca laranja** e cerque **qualquer grupo de casas** (sem incluir o Castelo `q` dentro da cerca).
- A regra diz: **tem que existir pelo menos 1 ponte inteira atravessando de fora para dentro da cerca!**

**Por que o Modelo $(F_2)$ é matematicamente "mais esperto" que o $(F_1)$?**  
Antes de escolher 0 ou 1, os programas de matemática tentam uma "trapaça temporária" chamada *relaxação linear*, onde podem ligar **pedaços de estrada** (tipo `0,2` de uma estrada).
- No modelo dos **canos de água ($F_1$)**, duas casas conseguem trapacear ligando um "caninho minúsculo" vindo do Castelo e quase 1 cano inteiro uma para a outra. O computador acha isso válido na versão fracionária!
- No modelo da **cerca ($F_2$)**, a cerca grita na hora: *"Ei! Meia ponte não vale! A soma das pontes atravessando a cerca tem que ser pelo menos 1 INTEIRO!"*.
- **O problema de $(F_2)$:** existem bilhões e bilhões de jeitos de desenhar cercas em um mapa de 500 cidades! Então não dá para escrever todas de uma vez — só adicionamos uma cerca nova quando flagarmos o computador trapaceando. Por isso usamos $(F_1)$ para resolver e $(F_2)$ para provar que os limites dele são ainda mais apertados!

### Faxina antes de começar (Pré-processamento)
Antes de mandar o mapa para o solver, fazemos uma faxina inteligente que não perde a melhor resposta:
- Estradas que entram no Castelo ou dão volta no mesmo escritório? **Lixo!**
- Prensa mais cara que o orçamento inteiro ($b_p > B$)? **Nunca vai dar para comprar ($y_p = 0$).**
- Prensa grátis ($b_p = 0$)? **Se usar a estrada, pega o desconto sempre ($y_p = x_p$).**
- Duas estradas ligando os mesmos dois escritórios, sendo uma pior em tudo (mais cara sem prensa, mais cara com prensa e prensa mais cara)? **Joga a pior fora!**

---

## Capítulo 3: O Truque da Mochila + O Canguru da Árvore de Fenwick!

Quando o mapa tem **500 escritórios e quase 6.000 estradas**, o método exato pode demorar muito. Então criamos um jogador super rápido (**Simulated Annealing**) que testa milhões de mapas diferentes em poucos segundos!

Para ficar MUITO rápido, fizemos uma separação esperta:
- O jogador **só escolhe o mapa de estradas** (guardando, para cada escritório, **quem é o "pai"** dele — ou seja, de qual estrada ele recebe a cópia).
- Ele **não** precisa adivinhar quais prensas comprar! Dado um mapa de estradas, escolher as prensas é exatamente o famoso **Problema da Mochila**: encher a mochila (orçamento $B$) com as prensas que dão mais desconto.

![Mochila das Prensas e Pulos Rápidos na Árvore de Fenwick](imagens/02_mochila_prefixo_fenwick.jpg)

### Passo A: A Fila do Melhor Custo-Benefício (Guloso de Prefixo)
Olhe o lado esquerdo da imagem acima!
1. Primeiro, qualquer prensa **grátis** ($b_p = 0$) entra direto, sem ocupar espaço na mochila!
2. Depois, colocamos todas as outras prensas em **fila indiana**, da que dá mais desconto por moeda gasta ($s_p / b_p$) até a pior.
3. Vamos colocando as prensas na mochila **na ordem da fila**, e na **primeira que não couber** (a placa vermelha **"PARA AQUI!"**), nós **paramos imediatamente**! Não tentamos pular para ver se a próxima lá atrás cabe.

> **Pergunta esperta:** *"Ué, mas parar na primeira que não cabe não pode deixar um espacinho sobrando na mochila?"*  
> **SIM!** Pode deixar um pequeno erro — mas é um erro **garantidamente pequeno** (nunca passa do desconto de **uma única prensa**!). E em troca ganhamos um superpoder absurdo...

### Passo B: O Canguru da Árvore de Fenwick (Pulos de 4, 2, 1!)
Olhe o lado direito da imagem!
- Cada vez que o nosso jogador muda **uma única estrada** do mapa, uma prensa sai da fila e outra entra.
- Se fôssemos somar as prensas uma por uma desde a pedra 1 até a pedra 500 toda vez que mexêssemos numa estrada, perderíamos muito tempo.
- Então guardamos os pesos e descontos em **duas Árvores de Fenwick** (pense num sistema de placares onde já estão pré-somados blocos de 1, 2, 4, 8, 16... pedras!).
- Quando queremos descobrir onde está a placa **"PARA AQUI!"**, o canguru **não pisa em todas as pedras**:
  - Ele pergunta: *"Se eu der um pulão de 4 pedras, o peso ainda cabe na mochila?"* — Se sim, pula!
  - Depois testa um pulo de 2 pedras... depois um pulinho de 1 pedra!
- Em um mapa com **6.000 estradas**, em vez de dar 500 passinhos, o canguru acha o ponto exato de parada e já soma todo o desconto em **apenas 13 pulos** ($O(\log m)$)! É por isso que nosso programa em C++ testa milhões de mapas por segundo!

---

## Capítulo 4: O Explorador da Montanha — Simulated Annealing (Têmpera Simulada)

Agora junte tudo e imagine que **cada mapa possível de estradas** é um lugar em uma paisagem cheia de montanhas e vales:
- **Quanto mais BAIXO você estiver, menor o custo em moedas (melhor!).**
- Seu objetivo é achar o **vale mais fundo de todos** (onde está o troféu de ouro!).

![Infográfico da Têmpera Simulada (Simulated Annealing)](imagens/04_simulated_annealing.jpg)

### Por que não descer sempre para baixo?
Se você só der passos para baixo, assim que entrar no primeiro buraco raso (**"Armadilha / Mínimo Local"** na imagem!), você fica preso lá para sempre — porque todo passo ao redor sobe!

### A sacada genial inspirada nos ferreiros!
O nome *Simulated Annealing* vem de como ferreiros aquecem e esfriam o metal devagar para deixá-lo super resistente:

1. **Começamos no "QUENTE" (Temperatura $T$ alta):**  
   O explorador está cheio de energia! Se um passo desce (fica mais barato), ele **sempre aceita**. Mas se o passo **sobe** (fica um pouco mais caro), quando está quente ele **muitas vezes aceita subir mesmo assim**! Isso permite pular para fora das armadilhas e conhecer o mapa inteiro.
   - *Como escolhemos quão quente começar ($T_0$)?* Fazemos alguns testes rapidinhos antes de começar de verdade, ajustando o termômetro até o explorador aceitar cerca de **90%** das subidas ($p_i = 0,9$). Assim funciona igualmente bem quer o mapa custe 50 moedas ou 5 milhões!
2. **Vamos "ESFRIANDO" devagar ($T \leftarrow r \cdot T$, por exemplo multiplicando por `0,98`):**  
   A cada rodada, o explorador dá muitos passos e depois a temperatura cai um pouquinho. Quanto mais frio fica, menos vontade ele tem de subir montanhas, e mais ele foca em descer até o fundo do melhor vale que descobriu!
3. **Quando parar (Congelou!)?**  
   Quando ele passa **5 rodadas seguidas** quase não aceitando mais nenhum movimento (menos de 2%) sem achar nada melhor, dizemos que o sistema **esfriou**.
   - **Bônus (Reaquecimento):** também testamos uma versão onde, quando esfria, damos um "café quentinho" para o explorador (voltamos para a melhor solução já achada com metade da temperatura inicial, no máximo 5 vezes) para ver se ele descobre um vale ainda mais fundo!

### O Juiz Exato e a Prateleira Top 20 (Arquivo Elite)
Lembra que o truque do canguru (guloso de prefixo) dava uma **nota aproximada** rapidinha para cada mapa?  
Pode acontecer de o mapa #2 na nota aproximada na verdade ser o **#1 de verdade** quando arrumamos a mochila com perfeição!

Por isso, olhe o canto superior direito da imagem acima:
- Mantemos uma prateleira de troféus chamada **Arquivo Elite** com os **20 melhores mapas diferentes** encontrados até agora.
- No final de cada nível de temperatura, chamamos o **"Juiz Exato"** — um algoritmo de **Programação Dinâmica (DP)** que resolve a mochila 0-1 **100% sem erro** para aqueles 20 mapas (leva só alguns milissegundos!).
- No final do jogo, **nunca** devolvemos o #1 da nota aproximada: sempre devolvemos o **verdadeiro campeão escolhido pelo Juiz Exato**!

---

## Capítulo 5: Como o Explorador muda o mapa e como foi na prática?

![O movimento Troca de Pai e os Resultados Reais do nosso SA](imagens/05_troca_de_pai_e_resultados.png)

### O único movimento do jogo: "Troca de Pai"
Olhe o lado esquerdo da imagem acima!
Para testar um mapa vizinho, o computador faz algo super simples:
1. Sorteia um escritório qualquer (por exemplo, o **4**).
2. Sorteia uma estrada qualquer que chegue no **4** (por exemplo, trocar a seta `2 -> 4` por `3 -> 4`).
3. **Repare que legal:** quando o **4** muda de pai, o **5** (que era filho do **4**) vai **junto com ele automaticamente**! Um único passinho consegue mexer em galhos inteiros da árvore!
4. **E se o sorteio tentar ligar o 5 como pai do 4?** (Caixa vermelha embaixo!)  
   Subimos a partir do **5** seguindo os pais até o Castelo: `5 -> 4` — **BATEU NO PRÓPRIO 4!** Logo isso criaria o ciclo proibido `4 <-> 5`!
   - **Detalhe genial de matemática justa:** quando dá ciclo (ou sorteia a mesma estrada de antes), **não sorteamos de novo** — contamos como uma tentativa parada. Por quê? Porque assim a chance de ir do Mapa A para o Mapa B é **exatamente igual** à chance de voltar do Mapa B para o Mapa A (um dado perfeitamente justo!). Sem isso, a matemática do Simulated Annealing ficaria torta!

### E funcionou na vida real? (Olhe o gráfico à direita!)
Testamos nosso programa compilado em C++ contra o resolvedor exato (MILP) e **100% das respostas foram conferidas por um verificador independente** (um fiscal separado que checa todas as regras do zero):

- **Barras cinzas (Só Chu–Liu/Edmonds no início):** começava entre **+7% e +18% mais caro** do que a resposta perfeita.
- **Barras azuis (Nosso Simulated Annealing):**
  - Em 15, 25 e 40 escritórios: achou a resposta **100% PERFEITA (0,0% de erro)** em menos de 1 décimo de segundo!
  - Em 100, 200 e 300 escritórios: chegou a impressionantes **+0,03% a +0,40%** da resposta perfeita em poucos segundos!
- **A prateleira Top 20 salvou a pátria?** **SIM!** Nos mapas grandes (100, 300 e 500 escritórios), em **2 de cada 3 vezes**, o verdadeiro campeão escolhido pelo Juiz Exato **não** era o 1º colocado da nota aproximada!

---

## Colinha de 30 segundos para você explicar para qualquer pessoa!

Se alguém te perguntar *"O que faz o seu trabalho?"*, diga exatamente isso:

1. **O Problema:** "Temos um mapa de escritórios que precisam receber cópias de um documento vindo de um castelo sem fazer ciclos, e um orçamento limitado para comprar prensas que dão desconto no custo das estradas."
2. **Os Modelos Exatos:** "Modelamos em programação inteira usando canos de água ($F_1$) para impedir ciclos desconectados, e comparamos com o modelo de cercas/cortes ($F_2$), que é mais apertado porque não aceita 'meias pontes'."
3. **A Heurística (Simulated Annealing):** "Para mapas gigantes, fazemos um explorador que troca o pai de um escritório por vez. Ele avalia a mochila de prensas em velocidade absurda usando uma fila de custo-benefício e pulos de potência de 2 (Árvore de Fenwick). Como essa avaliação rápida é aproximada, guardamos os 20 melhores mapas numa prateleira elite e chamamos um juiz exato (Programação Dinâmica) para escolher o verdadeiro campeão!"
4. **Confiabilidade:** "Tudo foi feito em C++17 puro, sem bibliotecas externas, e cada resposta é auditada por um verificador independente."
