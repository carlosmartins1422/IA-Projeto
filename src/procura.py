# Procura em grafos. Os custos são medidos em passos de simulação.

import heapq
import math
from collections import deque
from contextvars import ContextVar

from heuristicas import (
    heuristica_referencia,
    heuristica_obstaculos,
    heuristica_risco
)


# Observação opcional da GUI. Fora da janela não recolhemos os nós.
registo_gui = ContextVar("registo_gui", default=None)


def _observar(algoritmo, origem, objetivos):
    registo = registo_gui.get()
    if registo is None:
        return None
    expandidos = []
    registo.append((algoritmo, origem, sorted(objetivos), expandidos))
    return expandidos


def custo_aresta(comprimento, velocidade):
    # Decisão da Fase 1: custo = ceil(comprimento / velocidade), em passos de tempo
    return math.ceil(comprimento / velocidade)


def custo_caminho(ambiente, caminho, velocidade):
    # Soma dos custos das arestas de um caminho (lista de nós).
    # Usa o grafo completo (ambiente.grafo) porque só mede o caminho, não o procura.
    total = 0
    for u, v in zip(caminho, caminho[1:]):
        total += custo_aresta(ambiente.grafo[u][v], velocidade)
    return total


def rota_recarga(ambiente, origem, consumo, estacoes):
    """Dijkstra nas ligações de voo. Devolve (energia, estação, caminho) ou None."""
    ambiente = ambiente.mapa_voo()
    destinos = {}
    for identificador in sorted(estacoes):
        local = ambiente.estacoes[identificador]["local"]
        destinos.setdefault(local, identificador)
    if not destinos:
        return None

    custos = {origem: 0}
    pai = {origem: None}
    fila = [(0, origem)]
    while fila:
        energia, no = heapq.heappop(fila)
        if energia > custos[no]:
            continue
        if no in destinos:
            caminho = [no]
            while pai[caminho[-1]] is not None:
                caminho.append(pai[caminho[-1]])
            return energia, destinos[no], caminho[::-1]

        for vizinho, comprimento in ambiente.vizinhos(no).items():
            novo = energia + comprimento * consumo
            if novo < custos.get(vizinho, math.inf):
                custos[vizinho] = novo
                pai[vizinho] = no
                heapq.heappush(fila, (novo, vizinho))
    return None


def bfs(ambiente, origem, objetivo, velocidade=1):
    # Procura Primeiro em Largura (fronteira FIFO + conjunto explorado).
    # objetivo: um nó (str) ou um conjunto de nós (ex.: ambiente.saidas).
    # Devolve um dicionário: sucesso, caminho, custo, nos_explorados.
    objetivos = {objetivo} if isinstance(objetivo, str) else set(objetivo)
    ordem = _observar("BFS", origem, objetivos)

    def resultado(sucesso, caminho, explorados):
        custo = custo_caminho(ambiente, caminho, velocidade) if sucesso else None
        return {"sucesso": sucesso, "caminho": caminho,
                "custo": custo, "nos_explorados": explorados}

    if origem not in ambiente.grafo:
        return resultado(False, [], 0)

    # Teste do objetivo no estado inicial
    if origem in objetivos:
        return resultado(True, [origem], 0)

    fronteira = deque([origem])      # fila FIFO
    pai = {origem: None}             # guarda de onde veio cada nó (reconstrói o caminho)
    explorados = 0                   # nº de nós expandidos

    while fronteira:
        atual = fronteira.popleft()  # o mais antigo = o menos profundo
        explorados += 1
        if ordem is not None:
            ordem.append(atual)

        # sorted -> desempate por identificador (regra da Fase 1)
        for vizinho in sorted(ambiente.vizinhos(atual)):
            if vizinho in pai:       # já está na fronteira ou já foi explorado
                continue
            pai[vizinho] = atual
            if vizinho in objetivos:  # teste do objetivo ao gerar o nó (como nos slides)
                caminho = _reconstruir(pai, vizinho)
                return resultado(True, caminho, explorados)
            fronteira.append(vizinho)

    return resultado(False, [], explorados)   # fronteira vazia: sem caminho


def dfs(ambiente, origem, objetivo, velocidade=1):
    """Profundidade com pilha explícita, sem voltar a expandir nós visitados."""
    objetivos = {objetivo} if isinstance(objetivo, str) else set(objetivo)
    ordem = _observar("DFS", origem, objetivos)
    pilha = [(origem, None)] if origem in ambiente.grafo else []
    pai = {}
    while pilha:
        atual, anterior = pilha.pop()
        if atual in pai:
            continue
        # Fixar o pai ao retirar da pilha permite aprofundar o ramo atual.
        pai[atual] = anterior
        if atual in objetivos:
            caminho = _reconstruir(pai, atual)
            return {"sucesso": True, "caminho": caminho,
                    "custo": custo_caminho(ambiente, caminho, velocidade),
                    "nos_explorados": len(pai) - 1}
        if ordem is not None:
            ordem.append(atual)
        # O menor identificador é o último a entrar e o primeiro a sair.
        for vizinho in sorted(ambiente.vizinhos(atual), reverse=True):
            if vizinho not in pai:
                pilha.append((vizinho, atual))
    return {"sucesso": False, "caminho": [], "custo": None, "nos_explorados": len(pai)}


def _reconstruir(pai, no):
    caminho = []
    while no is not None:
        caminho.append(no)
        no = pai[no]
    return caminho[::-1]


def custo_uniforme(ambiente, origem, objetivo, velocidade=1):
    """UCS dá prioridade ao menor custo acumulado g."""
    return _procura_prioritaria(ambiente, origem, objetivo, velocidade, "UCS",
                                lambda no: 0, lambda g, h: g)


def gulosa(ambiente, origem, objetivo, velocidade=1, heuristica=None):
    """A procura gulosa escolhe pela estimativa h e regista o custo real à parte."""
    return _procura_prioritaria(ambiente, origem, objetivo, velocidade, "Gulosa",
                                heuristica, lambda g, h: h)


def a_estrela(ambiente, origem, objetivo, velocidade=1, heuristica=None):
    """A* combina o custo acumulado e a estimativa até ao objetivo."""
    return _procura_prioritaria(ambiente, origem, objetivo, velocidade, "A*",
                                heuristica, lambda g, h: g + h)


PESO_PADRAO = 1.5


def validar_peso(peso):
    try:
        valor = float(str(peso).replace(",", "."))
    except ValueError:
        raise ValueError("O peso do Weighted A* deve ser um número.") from None
    if not math.isfinite(valor) or valor < 1:
        raise ValueError("O peso do Weighted A* deve ser finito e pelo menos 1.")
    return valor


def weighted_astar(ambiente, origem, objetivo, velocidade=1, heuristica=None, peso=PESO_PADRAO):
    """Só a prioridade pondera h. O custo devolvido continua a ser o tempo real."""
    peso = validar_peso(peso)
    return _procura_prioritaria(ambiente, origem, objetivo, velocidade,
                                f"Weighted A* (w={peso:g})", heuristica,
                                lambda g, h: g + peso * h)


def _procura_prioritaria(ambiente, origem, objetivo, velocidade, nome, heuristica, prioridade):
    objetivos = {objetivo} if isinstance(objetivo, str) else set(objetivo)
    ordem = _observar(nome, origem, objetivos)

    if origem not in ambiente.grafo:
        return {"sucesso": False, "caminho": [], "custo": None, "nos_explorados": 0}

    if heuristica is None:
        heuristica = heuristica_referencia(ambiente, objetivos, velocidade)

    g = {origem: 0}                  # melhor custo conhecido desde a origem até cada nó
    pai = {origem: None}
    fronteira = [(prioridade(0, heuristica(origem)), origem)]
    fechados = set()                 # nós já expandidos
    explorados = 0

    while fronteira:
        _, atual = heapq.heappop(fronteira)
        if atual in fechados:        # entrada repetida/antiga na heap
            continue

        # Testar o objetivo quando sai da fila, não quando é descoberto.
        if atual in objetivos:
            caminho = _reconstruir(pai, atual)
            return {"sucesso": True, "caminho": caminho,
                    "custo": g[atual], "nos_explorados": explorados}

        fechados.add(atual)
        explorados += 1
        if ordem is not None:
            ordem.append(atual)

        for vizinho, comp in sorted(ambiente.vizinhos(atual).items()):
            if vizinho in fechados:
                continue
            h = heuristica(vizinho)
            if h == math.inf:        # nunca chegará a um objetivo: não vale a pena
                continue
            novo_g = g[atual] + custo_aresta(comp, velocidade)
            if vizinho not in g or novo_g < g[vizinho]:   # caminho melhor encontrado
                g[vizinho] = novo_g
                pai[vizinho] = atual
                heapq.heappush(fronteira, (prioridade(novo_g, h), vizinho))

    return {"sucesso": False, "caminho": [], "custo": None, "nos_explorados": explorados}


def procurar(ambiente, origem, objetivo, velocidade=1,
             algoritmo="astar", heuristica="referencia", peso=PESO_PADRAO):
    sem_heuristica = {"bfs": bfs, "dfs": dfs, "ucs": custo_uniforme}
    if algoritmo in sem_heuristica:
        return sem_heuristica[algoritmo](ambiente, origem, objetivo, velocidade)

    informadas = {"astar": a_estrela, "gulosa": gulosa, "wastar": weighted_astar}
    if algoritmo not in informadas:
        raise ValueError("Algoritmo desconhecido")
    heuristicas = {
        "referencia": heuristica_referencia,
        "obstaculos": heuristica_obstaculos,
        "risco": heuristica_risco
    }
    if heuristica not in heuristicas:
        raise ValueError("Heurística desconhecida")
    h = heuristicas[heuristica](ambiente, objetivo, velocidade)
    if algoritmo == "wastar":
        return weighted_astar(ambiente, origem, objetivo, velocidade, h, peso)
    return informadas[algoritmo](ambiente, origem, objetivo, velocidade, h)
