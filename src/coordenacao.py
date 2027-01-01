# DECISÕES DOS DRONES
# Implementada: perseguição direta (estratégia de REFERÊNCIA): cada drone persegue o
# intruso conhecido que lhe fica mais próximo, sem coordenação entre drones.
# Por implementar (Fase 4): estratégia ORIGINAL do grupo: cooperar/atribuir alvos,
# protegendo uma saída ou antecipando a interceção, em vez de todos perseguirem o mesmo.

from collections import deque
from math import isfinite
from copy import copy
import time

from procura import a_estrela, custo_aresta, procurar, PESO_PADRAO, validar_peso


def custo_previsto_tarefa(drone, passos_voo, passos_espera=0):
    """Estima voo e espera sem alterar o drone nem prever futuras recargas.

    O custo adicional compara a tarefa com ficar parado durante o mesmo
    período. Os passos de voo correspondem ao custo temporal da procura.
    """
    if any(type(n) is not int or n < 0 for n in (passos_voo, passos_espera)):
        raise ValueError("Os tempos de voo e espera devem ser inteiros não negativos.")

    # Tal como na simulação, esperar no nó inicial não ativa o drone.
    ativacao = drone.custo_ativacao if passos_voo and not drone.foi_ativado else 0
    voo = passos_voo * drone.custo_voo
    espera = passos_espera * drone.custo_parado if drone.foi_ativado or passos_voo else 0
    total = ativacao + voo + espera
    parado = (passos_voo + passos_espera) * drone.custo_parado if drone.foi_ativado else 0
    return {
        "ativacao": ativacao,
        "voo": voo,
        "espera": espera,
        "total": total,
        "se_ficar_parado": parado,
        "adicional": total - parado,
    }


def saltos_ate(ambiente, origem, maximo):
    # BFS limitada: devolve {nó: nº de saltos} para todos os nós a <= 'maximo' saltos.
    # O mapa recebido determina quais os obstáculos que bloqueiam a passagem.
    saltos = {origem: 0}
    fila = deque([origem])
    while fila:
        no = fila.popleft()
        if saltos[no] == maximo:      # já no limite: não alargar mais
            continue
        for vizinho in ambiente.vizinhos(no):
            if vizinho not in saltos:
                saltos[vizinho] = saltos[no] + 1
                fila.append(vizinho)
    return saltos

    
def posicao_observada(ambiente, agente, visiveis, movimentos, conhecidos):
    """Primeira deteção num nó. Numa travessia visível, prever o destino."""
    if agente.id not in movimentos:
        return agente.posicao if agente.posicao in visiveis else None
    if agente.id not in conhecidos:
        return None
    movimento = movimentos[agente.id]
    origem, destino = movimento["origem"], movimento["destino"]
    if origem in visiveis and destino in visiveis and destino in ambiente.vizinhos(origem):
        return destino
    return None


class PerseguicaoDireta:
    def __init__(self, algoritmo="astar", heuristica="referencia", peso=PESO_PADRAO):
        self.conhecimento = {}
        self.velocidades_detetadas = {}
        self.algoritmo = algoritmo
        self.peso = validar_peso(peso)
        self.heuristica = heuristica
        self.n_pesquisas = 0
        self.nos_explorados = 0
        self.tempo_pesquisa = 0.0

    def procurar_percurso(self, ambiente, origem, destino, velocidade, algoritmo=None):
        inicio = time.perf_counter()
        r = procurar(ambiente.mapa_voo(), origem, destino, velocidade,
                        algoritmo or self.algoritmo, self.heuristica, self.peso)
        self.tempo_pesquisa += time.perf_counter() - inicio
        self.n_pesquisas += 1
        self.nos_explorados += r["nos_explorados"]
        return r

    def esquecer_alvo(self, alvo):
        self.conhecimento.pop(alvo, None)
        self.velocidades_detetadas.pop(alvo, None)

    def atualizar_conhecimento(self, ambiente, drones, intrusos, em_transito=()):
        # 1) Deteção: um intruso ativo é detetado se algum drone o vê dentro do seu alcance.
        ativos = {i.id: i for i in intrusos if i.estado == "ativo"}
        detetados = {}
        voo = ambiente.mapa_voo()
        for drone in drones:
            visiveis = saltos_ate(voo, drone.posicao, drone.alcance_deteccao)
            for id_intruso, intruso in ativos.items():
                posicao = posicao_observada(voo, intruso, visiveis, em_transito, self.conhecimento)
                if posicao is not None:
                    detetados[id_intruso] = posicao

        # 2) Esquecer intrusos que já não estão ativos (capturados ou fugidos)
        for id_intruso in list(self.conhecimento):
            if id_intruso not in ativos:
                self.esquecer_alvo(id_intruso)

        # 3) Partilhar a posição e a velocidade apenas dos intrusos observados.
        self.conhecimento.update(detetados)
        for id_intruso in detetados:
            self.velocidades_detetadas[id_intruso] = ativos[id_intruso].velocidade

        # 4) Se um drone chegou à última posição conhecida e o intruso não lá está,
        #    a pista perdeu-se: esquecer
        for id_intruso, posicao in list(self.conhecimento.items()):
            if id_intruso not in detetados and any(d.posicao == posicao for d in drones):
                self.esquecer_alvo(id_intruso)

        return detetados

    def decidir(self, ambiente, drone):
        # Escolhe o alvo conhecido com MENOR CUSTO de deslocação (A*) e devolve o plano.
        # Devolve None se não há alvos conhecidos ou nenhum é alcançável.
        melhor = None
        for id_intruso in sorted(self.conhecimento):       # sorted -> desempate por id
            destino = self.conhecimento[id_intruso]
            r = self.procurar_percurso(ambiente, drone.posicao, destino, drone.velocidade)
            if not r["sucesso"]:
                continue
            if melhor is None or r["custo"] < melhor["custo"]:
                melhor = {"alvo": id_intruso, "destino": destino,
                          "caminho": r["caminho"], "custo": r["custo"]}
        return melhor

    def decidir_todos(self, ambiente, drones, em_transito=()):
        # Cada drone decide sozinho (sem olhar para o que os outros fazem)
        return {d.id: self.decidir(ambiente, d) for d in drones}



def travessias_previstas(ambiente, caminho, velocidade, movimento=None):
    """Intervalos relativos ao instante atual, incluindo a travessia em curso."""
    tempo = 0
    if movimento:
        u, v = movimento["origem"], movimento["destino"]
        tempo = movimento["tempo_restante"]
        inicio = tempo - custo_aresta(ambiente.grafo[u][v], velocidade)
        yield u, v, inicio, tempo
    for u, v in zip(caminho, caminho[1:]):
        if not ambiente.portas.get(frozenset((u, v)), True):
            break
        fim = tempo + custo_aresta(ambiente.grafo[u][v], velocidade)
        yield u, v, tempo, fim
        tempo = fim


def preve_captura(fuga, voos):
    """Compara os planos atuais com a rota estimada até à saída, sem barreira nova."""
    chegadas = set()
    corredores = {}
    for u, v, inicio, fim in fuga:
        chegadas.add((v, fim))
        corredores.setdefault((u, v), []).append((inicio, fim))

    for voo in voos:
        for u, v, inicio, fim in voo:
            if (v, fim) in chegadas:
                return True
            # Sentidos opostos: as travessias têm de coincidir no tempo.
            for partida, chegada in corredores.get((v, u), ()):
                if inicio < chegada and partida < fim:
                    return True
            # Mesmo sentido: o drone entra depois e chega primeiro.
            for partida, chegada in corredores.get((u, v), ()):
                if partida < inicio and fim < chegada:
                    return True
    return False


class CoordenacaoCooperativa(PerseguicaoDireta):
    controla_barreiras = False
    reforca_ultimo_intruso = True

    def __init__(self, algoritmo="astar", heuristica="referencia", peso=PESO_PADRAO):
        super().__init__(algoritmo, heuristica, peso)
        self.planos = {}

    def esquecer_alvo(self, alvo):
        super().esquecer_alvo(alvo)
        self.planos = {ident: plano for ident, plano in self.planos.items()
                       if plano["alvo"] != alvo}

    def avaliar_barreiras(self, ambiente, detetados, duracao_barreira, em_transito=None,
                          apenas_chave=None, voos=()):
        """Estima o atraso por alvo observado e barreira, sem alterar a missão.

        Os tempos contam a partir de agora. Mantemos os restantes obstáculos
        no estado atual e comparamos cada fecho isoladamente.
        """
        avaliacoes = []
        for alvo, posicao in sorted(detetados.items()):
            velocidade = self.velocidades_detetadas[alvo]
            rota = a_estrela(ambiente, posicao, ambiente.saidas, velocidade)
            if not rota["sucesso"]:
                continue

            # Na aresta, a posição observada é o destino da travessia em curso.
            movimento = (em_transito or {}).get(alvo)
            chegada = movimento["tempo_restante"] if movimento else 0
            tempo_base = chegada + rota["custo"]
            caminho = rota["caminho"]
            if voos and preve_captura(
                    travessias_previstas(ambiente, caminho, velocidade, movimento), voos):
                continue

            # Fechar uma ligação fora desta rota deixa o caminho mínimo intacto.
            for u, v in zip(caminho, caminho[1:]):
                if chegada >= duracao_barreira:
                    break
                chave = frozenset((u, v))
                if chave in ambiente.barreiras and (apenas_chave is None or chave == apenas_chave):
                    teste = copy(ambiente)
                    teste.barreiras = ambiente.barreiras.copy()
                    teste.alterar_barreira(u, v, True)
                    # Num grafo bidirecional, só as componentes dos extremos
                    # podem perder a sua saída ao remover esta ligação.
                    if teste.existe_rota_saida(u) and teste.existe_rota_saida(v):
                        desvio = a_estrela(teste, posicao, teste.saidas, velocidade)
                        atraso_desvio = desvio["custo"] - rota["custo"]
                        espera = duracao_barreira - chegada
                        beneficio = min(atraso_desvio, espera)
                        avaliacoes.append({
                            "alvo": alvo, "origem": u, "destino": v,
                            "chegada_barreira": chegada,
                            "saida_original": caminho[-1],
                            "tempo_sem_barreira": tempo_base,
                            "tempo_com_barreira": tempo_base + beneficio,
                            "beneficio": beneficio,
                            "resposta": "desviar" if atraso_desvio <= espera else "esperar",
                            "saida": desvio["caminho"][-1] if atraso_desvio <= espera else caminho[-1],
                        })
                chegada += custo_aresta(ambiente.grafo[u][v], velocidade)
        return avaliacoes

    def escolher_barreira(self, ambiente, avaliacoes, margens, intercecoes):
        """Escolhe um par barreira/drone. As margens já descontam o regresso."""
        candidatos = []
        voo = ambiente.mapa_voo()
        for avaliacao in avaliacoes:
            if avaliacao["beneficio"] < 2:
                continue
            saida = avaliacao["saida_original"]
            if intercecoes.get(saida, float("inf")) <= avaliacao["tempo_sem_barreira"]:
                continue
            for drone, margem in margens.items():
                visiveis = saltos_ate(voo, drone.posicao, drone.alcance_deteccao)
                if avaliacao["origem"] in visiveis or avaliacao["destino"] in visiveis:
                    candidatos.append({**avaliacao, "drone": drone.id, "margem": margem})

        # Maior atraso, depois maior reserva de bateria. IDs tornam os empates estáveis.
        return min(candidatos, default=None, key=lambda c: (
            -c["beneficio"], -c["margem"], c["alvo"], c["origem"], c["destino"], c["drone"]
        ))

    def _escolher_perseguidor(self, candidatos, livres):
        return min(candidatos, key=lambda plano: plano["custo"])

    def atribuir_perseguidores(self, ambiente, drones, alvos_reservados=()):
        planos = {}
        livres = {d.id: d for d in drones}
        alvos = set(self.conhecimento) - set(alvos_reservados)

        while livres and alvos:
            candidatos = []

            for id_drone, drone in sorted(livres.items()):
                for alvo in sorted(alvos):
                    destino = self.conhecimento[alvo]

                    r = self.procurar_percurso(
                        ambiente,
                        drone.posicao,
                        destino,
                        drone.velocidade
                    )

                    if not r["sucesso"]:
                        continue

                    candidatos.append({
                        "drone": id_drone,
                        "tipo": "perseguir",
                        "alvo": alvo,
                        "destino": destino,
                        "caminho": r["caminho"],
                        "custo": r["custo"]
                    })

            if not candidatos:
                break

            melhor = self._escolher_perseguidor(candidatos, livres)
            id_drone = melhor["drone"]
            planos[id_drone] = melhor

            del livres[id_drone]
            alvos.remove(melhor["alvo"])

        return planos, livres
    
    def _escolher_intercetor(self, candidatos, livres, tempo_intruso):
        return min(candidatos, key=lambda plano: plano["custo"])

    def atribuir_intercetores(self, ambiente, livres, saidas_reservadas=()):
        planos = {}
        if not livres or not ambiente.saidas:
            return planos
        saidas_guardadas = set(saidas_reservadas)

        for alvo, posicao in sorted(self.conhecimento.items()):

            # A previsão de fuga usa o mapa terrestre, incluindo as barreiras.
            previsao = a_estrela(
                ambiente,
                posicao,
                ambiente.saidas,
                velocidade=self.velocidades_detetadas[alvo]
            )

            if not previsao["sucesso"]:
                continue

            saida = previsao["caminho"][-1]
            tempo_intruso = previsao["custo"]

            if saida in saidas_guardadas:
                continue

            candidatos = []
            for id_drone, drone in sorted(livres.items()):
                r = self.procurar_percurso(ambiente, drone.posicao, saida, drone.velocidade)
                if not r["sucesso"] or r["custo"] > tempo_intruso:
                    continue

                candidatos.append({
                    "drone": id_drone,
                    "tipo": "intercetar",
                    "alvo": alvo,
                    "destino": saida,
                    "caminho": r["caminho"],
                    "custo": r["custo"]
                })

            if candidatos:
                melhor = self._escolher_intercetor(candidatos, livres, tempo_intruso)
                id_drone = melhor["drone"]
                planos[id_drone] = melhor
                saidas_guardadas.add(saida)
                del livres[id_drone]

        return planos    

    def decidir_todos(self, ambiente, drones, em_transito=(), *, ultimo_detetado=False):
        planos = {}
        alvos_reservados = set()
        saidas_reservadas = set()

        # Manter as tarefas dos drones em trânsito
        for id_drone in em_transito:
            plano = self.planos.get(id_drone)

            if plano is None:
                continue

            if plano["alvo"] not in self.conhecimento:
                continue

            planos[id_drone] = plano

            if plano["tipo"] == "perseguir":
                alvos_reservados.add(plano["alvo"])
            else:
                saidas_reservadas.add(plano["destino"])

        if self.reforca_ultimo_intruso and ultimo_detetado:
            # Reservar no máximo um intercetor, mantendo as travessias em curso.
            livres = {d.id: d for d in drones}
            if not saidas_reservadas and (alvos_reservados or len(livres) > 1):
                planos.update(self.atribuir_intercetores(ambiente, livres))
            for drone in livres.values():
                plano = self.decidir(ambiente, drone)
                if plano is not None:
                    planos[drone.id] = {**plano, "drone": drone.id, "tipo": "perseguir"}
        else:
            perseguidores, livres = self.atribuir_perseguidores(
                ambiente, drones, alvos_reservados
            )
            planos.update(perseguidores)
            planos.update(self.atribuir_intercetores(ambiente, livres, saidas_reservadas))

        # Guardar as tarefas atuais
        self.planos = planos

        return {d.id: planos.get(d.id) for d in drones}


class CooperativaEconomica(CoordenacaoCooperativa):
    """Minimiza o custo adicional dentro da tolerância de chegada ao alvo."""

    reforca_ultimo_intruso = False

    def __init__(self, algoritmo="astar", heuristica="referencia", peso=PESO_PADRAO,
                 tolerancia=2, poupanca_minima=1):
        super().__init__(algoritmo, heuristica, peso)
        if type(tolerancia) is not int or tolerancia < 0:
            raise ValueError("A tolerância deve ser um número inteiro de passos não negativo.")
        self.tolerancia = tolerancia
        if (type(poupanca_minima) not in (int, float)
                or not isfinite(poupanca_minima) or poupanca_minima < 0):
            raise ValueError("A poupança mínima deve ser finita e não negativa.")
        self.poupanca_minima = poupanca_minima

    def _escolher_perseguidor(self, candidatos, livres):
        # Mantém a ordem de prioridade dos alvos da cooperativa original.
        rapido = super()._escolher_perseguidor(candidatos, livres)
        limite = rapido["custo"] + self.tolerancia
        elegiveis = (p for p in candidatos
                     if p["alvo"] == rapido["alvo"] and p["custo"] <= limite)

        return self._mais_economico(elegiveis, livres)

    def _escolher_intercetor(self, candidatos, livres, tempo_intruso):
        return self._mais_economico(candidatos, livres, tempo_intruso)

    def _mais_economico(self, candidatos, livres, tempo_intruso=None):
        melhor_chave = None
        atual = None
        for plano in candidatos:
            drone = livres[plano["drone"]]
            tempo = plano["custo"]
            espera = 0 if tempo_intruso is None else tempo_intruso - tempo
            custo = custo_previsto_tarefa(drone, tempo, espera)
            ativar = not drone.foi_ativado and tempo > 0
            chave = (custo["adicional"], tempo, ativar, drone.id)
            if melhor_chave is None or chave < melhor_chave:
                melhor_chave, melhor = chave, plano

            # Só manter uma tarefa se o novo percurso ainda cumprir o prazo.
            anterior = self.planos.get(drone.id)
            if (anterior and anterior["tipo"] == plano["tipo"]
                    and anterior["alvo"] == plano["alvo"]
                    and (plano["tipo"] == "perseguir" or anterior["destino"] == plano["destino"])):
                atual = (custo["adicional"], plano)

        if atual is not None:
            custo_atual, plano_atual = atual
            if custo_atual - melhor_chave[0] < self.poupanca_minima:
                return plano_atual
        return melhor


class CooperativaComBarreiras(CoordenacaoCooperativa):
    """Mantém a distribuição cooperativa de tarefas e executa a melhor proposta."""
    controla_barreiras = True

    def deve_libertar(self, ambiente, chave, detetados, tempo, movimentos):
        """Só abrir antecipadamente se a observação confirmar que o atraso acabou."""
        bloqueio = ambiente.barreiras_temporarias[chave]
        alvo = bloqueio["alvo"]
        if alvo not in detetados:
            return False

        # Simular a abertura desta barreira, mantendo todos os outros bloqueios.
        aberto = copy(ambiente)
        aberto.barreiras_temporarias = ambiente.barreiras_temporarias.copy()
        del aberto.barreiras_temporarias[chave]
        restante = bloqueio["fim"] - tempo
        opcoes = self.avaliar_barreiras(
            aberto, {alvo: detetados[alvo]}, restante, movimentos, apenas_chave=chave
        )
        # O custo de ativação já foi pago. Mesmo um passo de atraso ainda é útil.
        return not any(opcao["beneficio"] > 0 for opcao in opcoes)
