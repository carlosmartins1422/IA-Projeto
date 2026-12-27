# Resultados das experiências

Repetições por configuração: 30 sementes (1 a 30). As diferenças são emparelhadas pela mesma semente e o intervalo de confiança é de 95% (t de Student). Dados brutos em `relatorio/resultados/`.

## H1 — Coordenação (direta vs. cooperativa)

Cenários: 02_dinamico.json, 03_cooperacao.json. Procura: A* com heurística de referência.

| cenário | taxa direta | taxa coop. | Δ taxa (IC 95%) | custo direta | custo coop. | Δ custo (IC 95%) | Δ tempo captura (IC 95%) |
|---|---|---|---|---|---|---|---|
| 02_dinamico.json | 0.467 | 0.600 | 0.133 [0.036, 0.231] | 64.2 | 47.9 | -16.37 [-24.58, -8.15] | 3.65 [2.10, 5.20] |
| 03_cooperacao.json | 0.811 | 0.833 | 0.022 [-0.057, 0.102] | 102.6 | 90.1 | -12.47 [-25.74, 0.80] | 0.48 [-0.52, 1.48] |
| agregado | 0.639 | 0.717 | 0.078 [0.020, 0.136] | 83.4 | 69.0 | -14.42 [-22.82, -6.02] | 1.96 [1.04, 2.88] |

- Variação média do custo (agregado): -17.3%
- Critério taxa: não cumprido; critério custo: cumprido.
- **Veredicto H1: REFUTADA**

![H1 taxa de captura](resultados/h1_taxa_captura.svg)

![H1 custo total](resultados/h1_custo_total.svg)

## H2 — Número de drones

Estratégia cooperativa, A* com heurística de referência, cenário base com drones iguais (1 a 4).

| drones | taxa captura | custo total | custo por captura |
|---|---|---|---|
| 1 | 0.217 | 28.2 | 24.2 |
| 2 | 0.400 | 49.0 | 48.2 |
| 3 | 0.833 | 86.9 | 61.1 |
| 4 | 0.933 | 99.8 | 57.9 |

- Δ taxa 1→3: 0.617 [0.481, 0.753]
- Ganho 1→2: 0.183; ganho 3→4: 0.100
- Critérios: subida 1→3 cumprido; ganhos decrescentes cumprido; custo 4 > 1 cumprido.
- **Veredicto H2: CONFIRMADA**

![H2 taxa de captura](resultados/h2_taxa_captura.svg)

![H2 custo total](resultados/h2_custo_total.svg)

## H3 — Heurísticas próprias

Medição isolada no mapa de `02_dinamico.json`: todos os estados do mapa (inicial e após cada evento), todos os pares origem-destino (saídas e locais de bens) e velocidades 1, 2 e 3.

| heurística | pesquisas | nós explorados (média) | custo caminho (média) | tempo ms (média) |
|---|---|---|---|---|
| referencia | 5040 | 4.4 | 7.39 | 0.038 |
| obstaculos | 5040 | 4.4 | 7.39 | 0.059 |
| risco | 5040 | 4.3 | 7.54 | 0.065 |

- `obstaculos`: redução média de nós = 1.1%; pesquisas piores que o ótimo = 0.
- `risco`: pesquisas com caminho acima do ótimo = 618; excesso médio de custo = 2.2%.
- Critérios: obstáculos não cumprido; risco cumprido.
- **Veredicto H3: REFUTADA**

## Comparação exploratória — BFS vs. A* e heurísticas

Cenário `02_dinamico.json`, estratégia cooperativa, 30 sementes.

| procura | taxa captura | custo total | pesquisas (média) | nós explorados (média) | tempo pesquisa ms |
|---|---|---|---|---|---|
| BFS | 0.500 | 48.1 | 37.2 | 498.0 | 0.74 |
| A* referencia | 0.600 | 47.9 | 38.5 | 184.3 | 1.60 |
| A* obstaculos | 0.600 | 47.9 | 38.5 | 178.1 | 2.50 |
| A* risco | 0.600 | 50.9 | 42.1 | 185.6 | 2.81 |

## Comparação exploratória — perfis de intrusos

Cenários `perfil_recolhedor.json` e `perfil_oportunista.json`, A* com heurística de referência, 30 sementes.

| perfil | estratégia | taxa captura | custo total | valor perdido | valor recuperado |
|---|---|---|---|---|---|
| recolhedor | direta | 0.717 | 59.0 | 211.7 | 141.3 |
| recolhedor | cooperativa | 0.917 | 56.8 | 52.3 | 424.3 |
| oportunista | direta | 0.550 | 75.0 | 137.0 | 72.7 |
| oportunista | cooperativa | 0.567 | 123.5 | 137.3 | 118.3 |

## Leitura dos resultados

- H1: a coordenação cooperativa melhora a taxa de captura agregada em 7.8 pontos percentuais e reduz o custo total em 17.3%. O efeito é forte em `02_dinamico.json` e pequeno em `03_cooperacao.json`; o ganho agregado fica abaixo dos 10 pontos percentuais exigidos pelo critério, pelo que a hipótese não é confirmada tal como formulada.
- H2: mais drones aumentam claramente a taxa de captura (de 0.217 para 0.933), com ganhos decrescentes a partir de 3 drones e custo total crescente; o custo por captura estabiliza em 3–4 drones.
- H3: `obstaculos` mantém o custo ótimo em todas as pesquisas mas só reduz 1.1% dos nós (o mapa tem poucas ligações bloqueadas em cada estado, logo a informação extra é reduzida); `risco` encontra caminhos mais caros em 618 pesquisas, com excesso médio de 2.2%, confirmando que não é admissível.

Os veredictos são calculados automaticamente a partir dos critérios fixados em `HIPOTESES.md`; uma hipótese refutada não invalida o sistema, apenas indica que o efeito observado não atinge o limiar definido à priori.
