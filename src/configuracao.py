"""Criação de missões partilhada pelo terminal e pela interface gráfica."""
from coordenacao import PerseguicaoDireta, CoordenacaoCooperativa, CooperativaComBarreiras
from simulacao import Simulacao

ESTRATEGIAS = {
    "direta": PerseguicaoDireta,
    "cooperativa": CoordenacaoCooperativa,
    "barreiras": CooperativaComBarreiras,
}
ALGORITMOS = {"bfs": "BFS", "dfs": "DFS", "ucs": "UCS", "gulosa": "Gulosa", "astar": "A*"}
INFORMADOS = ("astar", "gulosa")
HEURISTICAS = ("referencia", "obstaculos", "risco")


def combinacoes_procura():
    for algoritmo in ALGORITMOS:
        for h in (HEURISTICAS if algoritmo in INFORMADOS else (None,)):
            yield algoritmo, h


def nome_procura(algoritmo, heuristica):
    nome = ALGORITMOS[algoritmo]
    return f"{nome} {heuristica}" if algoritmo in INFORMADOS else nome


def criar(caminho, modo, algoritmo, heuristica, semente=None):
    estrategia = ESTRATEGIAS[modo](algoritmo, heuristica)
    if isinstance(caminho, dict):
        return Simulacao.de_dados(caminho, estrategia=estrategia, semente=semente)
    return Simulacao.carregar(caminho, estrategia=estrategia, semente=semente)
