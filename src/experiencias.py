# EXPERIÊNCIAS E MÉTRICAS
# Fase 5, ponto 1 (feito): hipóteses de investigação e respetivo protocolo.
# Por implementar: correr as combinações, repetir com sementes, guardar CSV,
# produzir tabelas/gráficos e avaliar cada hipótese com o critério aqui fixado.
#
# Gerar o texto para o relatório (a partir da pasta do projeto):
#   python3 src/experiencias.py > relatorio/HIPOTESES.md

from dataclasses import dataclass

SEMENTES = tuple(range(1, 31))   # 30 repetições; a mesma semente em todas as variantes
NIVEL_CONFIANCA = 0.95           # IC das diferenças emparelhadas (mesma semente)


@dataclass(frozen=True)
class Hipotese:
    id: str
    titulo: str
    enunciado: str
    variavel: str       # variável independente (a única que muda)
    niveis: tuple
    fixas: tuple        # variáveis controladas
    cenarios: tuple
    metricas: tuple     # a primeira é a principal
    criterio: str       # quando se considera confirmada


HIPOTESES = (
    Hipotese(
        id="H1",
        titulo="Coordenação",
        enunciado=("A coordenação cooperativa captura mais intrusos do que a "
                   "perseguição direta, sem agravar significativamente o custo."),
        variavel="estratégia",
        niveis=("direta", "cooperativa"),
        fixas=("A* com heurística de referência", "3 drones",
               "mesmos intrusos, eventos e posições iniciais por semente"),
        cenarios=("02_dinamico.json", "03_cooperacao.json"),
        metricas=("taxa_captura", "custo_total", "tempo_captura_medio"),
        criterio=("A taxa de captura média sobe pelo menos 10 pontos percentuais "
                  "(IC 95% da diferença acima de 0) e o custo total médio não "
                  "sobe mais de 10%."),
    ),
    Hipotese(
        id="H2",
        titulo="Número de drones",
        enunciado=("Mais drones aumentam a taxa de captura, mas com ganhos "
                   "decrescentes e custo crescente."),
        variavel="número de drones",
        niveis=(1, 2, 3, 4),
        fixas=("estratégia cooperativa", "A* com heurística de referência",
               "drones iguais (velocidade, bateria, custos e alcance)",
               "mesmos intrusos e eventos por semente"),
        cenarios=("02_dinamico.json",),
        metricas=("taxa_captura", "custo_total", "custo_por_captura"),
        criterio=("A taxa de captura sobe de 1 para 3 drones (IC 95% acima de 0), "
                  "o ganho de 3 para 4 é menor do que o de 1 para 2 e o custo "
                  "total médio de 4 drones é superior ao de 1."),
    ),
    Hipotese(
        id="H3",
        titulo="Heurísticas próprias",
        enunciado=("A heurística 'obstaculos' expande menos nós do que a de "
                   "referência sem perder otimalidade; a 'risco', por não ser "
                   "admissível, devolve alguns caminhos mais caros."),
        variavel="heurística do A*",
        niveis=("referencia", "obstaculos", "risco"),
        fixas=("mesmos pares origem-destino, velocidades e estados do mapa "
               "(medição isolada, fora da missão)",),
        cenarios=("02_dinamico.json",),
        metricas=("nos_explorados", "custo_do_caminho", "tempo_pesquisa_ms"),
        criterio=("'obstaculos': pelo menos 10% menos nós em média e custo igual "
                  "ao ótimo em todas as pesquisas. 'risco': pelo menos um caminho "
                  "acima do ótimo, com excesso médio de custo até 10%."),
    ),
)


def para_markdown():
    linhas = [
        "# Hipóteses de investigação",
        "",
        f"Cada configuração é repetida com {len(SEMENTES)} sementes, iguais entre "
        f"variantes. As diferenças são emparelhadas, com intervalo de confiança "
        f"de {NIVEL_CONFIANCA:.0%}. Se o critério não for cumprido, a hipótese é "
        "refutada ou declarada inconclusiva (quando o intervalo não permite decidir).",
    ]
    for h in HIPOTESES:
        linhas += [
            "",
            f"## {h.id}. {h.titulo}",
            "",
            h.enunciado,
            "",
            f"- Variável independente: {h.variavel} "
            f"({', '.join(str(n) for n in h.niveis)})",
            f"- Variáveis controladas: {'; '.join(h.fixas)}",
            f"- Cenários: {', '.join(h.cenarios)}",
            f"- Métricas (principal primeiro): {', '.join(h.metricas)}",
            f"- Critério: {h.criterio}",
        ]
    return "\n".join(linhas)


if __name__ == "__main__":
    print(para_markdown())