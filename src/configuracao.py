"""Criação de missões partilhada pelo terminal e pela interface gráfica."""
from coordenacao import (PerseguicaoDireta, CoordenacaoCooperativa,
                         CooperativaComBarreiras, CooperativaEconomica)
from simulacao import Simulacao
from procura import PESO_PADRAO

ESTRATEGIAS = {
    "direta": PerseguicaoDireta,
    "cooperativa": CoordenacaoCooperativa,
    "barreiras": CooperativaComBarreiras,
    "economica": CooperativaEconomica,
}
ALGORITMOS = {"bfs": "BFS", "dfs": "DFS", "ucs": "UCS", "gulosa": "Gulosa", "astar": "A*", "wastar": "Weighted A*"}
INFORMADOS = ("astar", "gulosa", "wastar")
HEURISTICAS = ("referencia", "obstaculos", "risco")


def combinacoes_procura():
    for algoritmo in ALGORITMOS:
        for h in (HEURISTICAS if algoritmo in INFORMADOS else (None,)):
            yield algoritmo, h


def nome_procura(algoritmo, heuristica, peso=PESO_PADRAO):
    nome = ALGORITMOS[algoritmo]
    if algoritmo == "wastar":
        nome += f" (w={peso:g})"
    return f"{nome} {heuristica}" if algoritmo in INFORMADOS else nome


def criar(caminho, modo, algoritmo, heuristica, semente=None, peso=PESO_PADRAO):
    estrategia = ESTRATEGIAS[modo](algoritmo, heuristica, peso)
    if isinstance(caminho, dict):
        return Simulacao.de_dados(caminho, estrategia=estrategia, semente=semente)
    return Simulacao.carregar(caminho, estrategia=estrategia, semente=semente)
