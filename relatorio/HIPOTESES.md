# Hipóteses de investigação

Cada configuração é repetida com 30 sementes, iguais entre variantes. As diferenças são emparelhadas, com intervalo de confiança de 95%. Se o critério não for cumprido, a hipótese é refutada ou declarada inconclusiva (quando o intervalo não permite decidir).

## H1. Coordenação

A coordenação cooperativa captura mais intrusos do que a perseguição direta, sem agravar significativamente o custo.

- Variável independente: estratégia (direta, cooperativa)
- Variáveis controladas: A* com heurística de referência; 3 drones; mesmos intrusos, eventos e posições iniciais por semente
- Cenários: 02_dinamico.json, 03_cooperacao.json
- Métricas: taxa_captura, custo_total, tempo_captura_medio
- Critério: A taxa de captura média sobe pelo menos 10 pontos percentuais (IC 95% da diferença acima de 0) e o custo total médio não sobe mais de 10%.

## H2. Número de drones

Mais drones aumentam a taxa de captura, mas com ganhos decrescentes e custo crescente.

- Variável independente: número de drones (1, 2, 3, 4)
- Variáveis controladas: estratégia cooperativa; A* com heurística de referência; drones iguais (velocidade, bateria, custos e alcance); mesmos intrusos e eventos por semente
- Cenários: 02_dinamico.json
- Métricas: taxa_captura, custo_total, custo_por_captura
- Critério: A taxa de captura sobe de 1 para 3 drones (IC 95% acima de 0), o ganho de 3 para 4 é menor do que o de 1 para 2 e o custo total médio de 4 drones é superior ao de 1.

## H3. Heurísticas próprias

A heurística 'obstaculos' expande menos nós do que a de referência sem perder otimalidade; a 'risco', por não ser admissível, devolve alguns caminhos mais caros.

- Variável independente: heurística do A* (referencia, obstaculos, risco)
- Variáveis controladas: mesmos pares origem-destino, velocidades e estados do mapa (medição isolada, fora da missão)
- Cenários: 02_dinamico.json
- Métricas: nos_explorados, custo_do_caminho, tempo_pesquisa_ms
- Critério: 'obstaculos': pelo menos 10% menos nós em média e custo igual ao ótimo em todas as pesquisas. 'risco': pelo menos um caminho acima do ótimo, com excesso médio de custo até 10%.
