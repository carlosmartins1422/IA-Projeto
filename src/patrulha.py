"""Escolha de destinos de exploração e circuitos de patrulha."""
from collections import deque
import heapq
import re

from coordenacao import saltos_ate
from procura import custo_aresta


class ReservasPatrulha:
    """Previsões de cobertura para uma ronda de decisões, sem alterar observações."""
    def __init__(self):
        self.destinos = set()
        self.cobertos = set()

    def reservar(self, ambiente, drone, destino):
        self.destinos.add(destino)
        self.cobertos.update(saltos_ate(ambiente, destino, drone.alcance_deteccao))

    def redundante(self, ambiente, drone, destino):
        return destino in self.destinos or (
            destino in self.cobertos and
            self.cobertos.issuperset(saltos_ate(ambiente, destino, drone.alcance_deteccao))
        )


def ordem_patrulha(drone):
    # Os postos fixos e circuitos deixam menos opções do que a exploração livre.
    prioridade = {"sentinela": 0, "perimetral": 1, "guarda": 2, "explorador": 3}
    return prioridade[drone.perfil], drone.destino_patrulha is None, drone.id


def tempos_voo(voo, origem, velocidade):
    """Um só Dijkstra para estimar o tempo até cada nó acessível."""
    tempos = {origem: 0}
    fila = [(0, origem)]
    while fila:
        tempo, no = heapq.heappop(fila)
        if tempo > tempos[no]:
            continue
        for vizinho, comprimento in voo.vizinhos(no).items():
            novo = tempo + custo_aresta(comprimento, velocidade)
            if vizinho not in tempos or novo < tempos[vizinho]:
                tempos[vizinho] = novo
                heapq.heappush(fila, (novo, vizinho))
    return tempos


def destino_explorador(ambiente, drone, ultima_observacao, tempo, reservas=None):
    """Escolher um ponto de observação sem consultar posições dos intrusos."""
    reservas = reservas or ReservasPatrulha()
    tempos = tempos_voo(ambiente.mapa_voo(), drone.posicao, drone.velocidade)
    bens = {b["local"] for b in ambiente.bens.values() if b["disponivel"]}
    idades = {}
    for no in tempos:
        visto = ultima_observacao.get(no)
        # Nunca observado tem prioridade sobre qualquer instante, incluindo T0.
        idades[no] = tempo + 1 if visto is None else tempo - visto
        if no in reservas.cobertos:
            idades[no] = 0

    if not any(idades.values()):
        return None

    def prioridade(no):
        # A barreira permite o voo, mas bloqueia a visão a partir do destino.
        visiveis = saltos_ate(ambiente, no, drone.alcance_deteccao)
        mais_antigo = max(idades[v] for v in visiveis)
        cobertura = sum(idades[v] * (2 if v in bens else 1) for v in visiveis)
        pontuacao = cobertura / (1 + tempos[no])
        return (-mais_antigo, -pontuacao, tempos[no], no)

    candidatos = tempos.keys() - {drone.posicao} - reservas.destinos
    return min(candidatos, key=prioridade, default=None)


def circuito_perimetral(voo, centro, zona):
    """Encontrar uma volta com o menor número de ligações em torno do bem."""
    pontos = voo.coordenadas
    if not pontos:
        if not all(re.fullmatch(r"[A-Z]\d+", no) for no in zona):
            return []
        pontos = {no: (int(no[1:]), ord(no[0])) for no in zona}

    # Uma volta a rodear o bem cruza um raio horizontal para a direita
    # um número ímpar de vezes. Excluir segmentos que passem pelo próprio bem.
    x, y = pontos[centro]
    nos = zona - {centro}
    adj = {u: [] for u in nos}
    inicios = set()
    for u in nos:
        a, b = pontos[u]
        for v in sorted(voo.vizinhos(u).keys() & nos):
            c, d = pontos[v]
            if ((x-a)*(d-b) == (y-b)*(c-a)
                    and min(a,c) <= x <= max(a,c) and min(b,d) <= y <= max(b,d)):
                continue
            cruza = (b > y) != (d > y) and a + (y-b)*(c-a)/(d-b) > x
            adj[u].append((v, cruza))
            if cruza:
                inicios.add(u)

    melhor = []
    for inicio in sorted(inicios):
        # A BFS distingue chegar ao mesmo nó com paridade par ou ímpar.
        fila = deque([(inicio, False)])
        pai = {(inicio, False): None}
        fim = (inicio, True)
        while fila and fim not in pai:
            u, impar = fila.popleft()
            for v, cruza in adj[u]:
                estado = (v, impar != cruza)
                if estado not in pai:
                    pai[estado] = (u, impar)
                    fila.append(estado)
        if fim not in pai:
            continue
        ciclo = []
        estado = pai[fim]
        while estado is not None:
            ciclo.append(estado[0])
            estado = pai[estado]
        if not melhor or len(ciclo) < len(melhor):
            melhor = ciclo

    # No mapa o eixo vertical cresce para baixo. Área positiva = sentido horário.
    area = sum(pontos[u][0]*pontos[v][1] - pontos[v][0]*pontos[u][1]
               for u, v in zip(melhor, melhor[1:] + melhor[:1]))
    return melhor if area >= 0 else melhor[::-1]
