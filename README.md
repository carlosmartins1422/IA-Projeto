# Trabalho de IA 2026/27 — Estrutura mínima

## Demonstração de avarias nas estações de recarga

```bash
python3 src/main.py cenarios/09_recargas.json cooperativa astar referencia
```

Avança sem alterar a semente. No instante 1, o DR2 perde a reserva de R2.
No instante 3, o DR1 interrompe a carga em R1 e reserva R3. No instante 4,
R3 também falha e o drone termina a travessia em curso. No instante 8,
o DR1 volta a carregar em R1. A vermelho, o símbolo de recarga indica uma avaria.

Exemplo de evento na lista `eventos` do cenário

```json
{"tempo": 3, "tipo": "recarga", "estacao": "R1", "disponivel": false}
```

Usa `true` para reativar a estação. A falha no instante 3 mantém a energia
recebida entre os instantes 2 e 3. O nó continua transitável.

## Executar e gerar resultados

Todos os comandos são executados a partir da pasta do projeto. O programa usa apenas
a biblioteca padrão de Python (não precisa de instalar pacotes).

### Ver uma simulação

```bash
python3 src/main.py cenarios/02_dinamico.json cooperativa astar referencia
```

Mostra o mapa animado no terminal, passo a passo (`Enter` para avançar), seguido do
registo e dos resultados da missão. Útil para demonstrar o sistema e perceber o que
acontece em cada instante.

Os argumentos são: `cenário`, `modo` (`direta` ou `cooperativa`), `algoritmo`
(`bfs` ou `astar`) e `heurística` (`referencia`, `obstaculos` ou `risco`).
Sem argumentos corre `cenarios/02_dinamico.json direta astar referencia`.

Opções úteis:

```bash
# Sem mapa animado nem pausas: imprime só o registo e os resultados
python3 src/main.py cenarios/02_dinamico.json cooperativa astar referencia --silencioso

# Repetir a mesma simulação (sorteio reproduzível de entrada dos intrusos)
python3 src/main.py cenarios/02_dinamico.json cooperativa astar referencia --semente 7

# Comparar todas as combinações de estratégia, algoritmo e heurística num cenário
python3 src/main.py cenarios/02_dinamico.json --comparar --semente 1
```

### Gerar experiências e resultados

```bash
# Correr as três hipóteses (30 sementes cada) e as comparações exploratórias:
# escreve relatorio/RESULTADOS.md, os CSV e os gráficos SVG em relatorio/resultados/
python3 src/experiencias.py

# Só imprimir o texto das hipóteses (para relatorio/HIPOTESES.md)
python3 src/experiencias.py --hipoteses > relatorio/HIPOTESES.md

# Regenerar os cenários das experiências (cenarios/experiencias/)
python3 src/gerar_cenarios.py
```

Os gráficos SVG gerados abrem-se diretamente no browser (por exemplo,
`xdg-open relatorio/resultados/h2_taxa_captura.svg`), e os CSV podem ser abertos
no Excel/LibreOffice.

> Nota: a pasta `relatorio/resultados/` (CSV e gráficos SVG) é gerada por
> `src/experiencias.py` e não está versionada no Git. Depois de clonar o
> repositório, corre o comando acima para a recriar; o `relatorio/RESULTADOS.md`
> é versionado e refere esses gráficos.

### Testar

```bash
python3 -m unittest discover -s testes -v
```

Corre todos os testes automáticos (procura, simulação, coordenação e experiências).

---

**Tema:** Perseguição, interceção e coordenação de drones em labirintos dinâmicos.
**Objetivo desta pasta:** servir de ponto de partida, sem código implementado.
**Enunciado:** «2026_2027_Enunciado_TP_IA_PT_ VFinal-1.pdf» (4 páginas).

## O que vamos realmente construir

1. Um **grafo** para o edifício, com portas/barreiras, bens, saídas e recargas.
2. Um **simulador por passos temporais**, com drones e intrusos de velocidades/custos distintos,
   deteção, recolha de bens, captura, fuga e replaneamento quando o mapa muda.
3. **BFS** (não informado) e **A-star (A*)** (informado), usados como referências comparáveis.
4. **Duas heurísticas desenvolvidas pelo grupo** para apoiar a procura e testar o seu impacto.
5. Uma estratégia de **perseguição simples** e outra de **coordenação original** entre drones.
6. **Dois perfis de intrusos** (por exemplo: prioriza bens vs. prioriza fuga).
7. **Três hipóteses** testadas por experiências repetidas em cenários diferentes.

## Estrutura

- `src/` — oito módulos Python; por enquanto **só comentários** (nenhum algoritmo escrito).
- `cenarios/` — três ficheiros JSON válidos, **esqueletos incompletos** com campos por preencher.
- `testes/` — dois ficheiros Python apenas com instruções para futuros testes.
- `relatorio/GUIA_RELATORIO.md` — tópicos obrigatórios do relatório/apresentação.
- `PLANO_FASES.txt` — checklist por fases, em sequência, para uma pessoa desenvolver o projeto de ponta a ponta.

## Escolhas para manter o trabalho pequeno

- Começar com **um mapa pequeno**, um intruso e um drone; adicionar complexidade depois.
- Representar portas/barreiras como ligações que abrem/fecham, sem física 3D ou interface gráfica.
- Usar um ciclo de simulação simples, sem threads, servidor, base de dados ou interface web.
- Gerar dados e gráficos apenas se forem úteis à comparação; não criar infraestrutura extra.
- Escolher **uma** estratégia original e **duas** heurísticas próprias: não multiplicar variantes.
- Fazer **três cenários representativos** e repetições com sementes controladas.

## Decisões que temos de tomar antes de programar

- O que é uma posição/estado e qual é a ordem das ações em cada passo temporal?
- Como tratar velocidades diferentes, autonomia, recarga e custo operacional?
- Quando é que um intruso fica detetado, capturado ou consegue fugir?
- Como garantir que um cenário tem sempre rota de evacuação válida, como pede o enunciado?
- Qual é a função de custo comum às comparações? Que métricas não entram no custo?
- Como definir a coordenação original e as duas heurísticas sem confundi-las com BFS/A*?
- Que bibliotecas usar? Python standard chega para o núcleo; terceiros são opcionais.

## Limites de âmbito

**Não exigido pelo enunciado:** Ollama, LLMs, Prolog, aplicação web, GUI 3D, otimização
meta-heurística ou implementação de todos os algoritmos estudados em IA.
Esses conteúdos da cadeira podem ser úteis para ideias, mas não são necessários para
cumprir o trabalho.

**Nota:** esta estrutura é de planeamento, ainda não é um programa executável.
