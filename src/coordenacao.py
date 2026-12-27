# DECISÕES DOS DRONES
# Implementada: perseguição direta (estratégia de REFERÊNCIA): cada drone persegue o
# intruso conhecido que lhe fica mais próximo, sem coordenação entre drones.
# Por implementar (Fase 4): estratégia ORIGINAL do grupo: cooperar/atribuir alvos,
# protegendo uma saída ou antecipando a interceção, em vez de todos perseguirem o mesmo.

from collections import deque
import time

from procura import a_estrela, procurar

def saltos_ate(ambiente, origem, maximo):
    # BFS limitada: devolve {nó: nº de saltos} para todos os nós a <= 'maximo' saltos.
    # Usa só ligações abertas (porta fechada/barreira ativa bloqueiam a deteção).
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
    def __init__(self, algoritmo="astar", heuristica="referencia"):
        self.conhecimento = {}
        self.velocidades_detetadas = {}
        self.algoritmo = algoritmo
        self.heuristica = heuristica
        self.n_pesquisas = 0
        self.nos_explorados = 0
        self.tempo_pesquisa = 0.0

    # def procurar_percurso(self, ambiente, origem, destino, velocidade):
    #     return procurar(
    #         ambiente, origem, destino, velocidade,
    #         self.algoritmo, self.heuristica
    #     )
    
    def procurar_percurso(self, ambiente, origem, destino, velocidade):
        inicio = time.perf_counter()
        r = procurar(ambiente, origem, destino, velocidade,
                        self.algoritmo, self.heuristica)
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
        for drone in drones:
            visiveis = saltos_ate(ambiente, drone.posicao, drone.alcance_deteccao)
            for id_intruso, intruso in ativos.items():
                posicao = posicao_observada(ambiente, intruso, visiveis, em_transito, self.conhecimento)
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



class CoordenacaoCooperativa(PerseguicaoDireta):
    def __init__(self, algoritmo="astar", heuristica="referencia"):
        super().__init__(algoritmo, heuristica)
        self.planos = {}

    def esquecer_alvo(self, alvo):
        super().esquecer_alvo(alvo)
        self.planos = {ident: plano for ident, plano in self.planos.items()
                       if plano["alvo"] != alvo}

    def atribuir_perseguidores(self, ambiente, drones, alvos_reservados=()):
        planos = {}
        livres = {d.id: d for d in drones}
        alvos = set(self.conhecimento) - set(alvos_reservados)

        while livres and alvos:
            melhor = None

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

                    if melhor is None or r["custo"] < melhor["custo"]:
                        melhor = {
                            "drone": id_drone,
                            "tipo": "perseguir",
                            "alvo": alvo,
                            "destino": destino,
                            "caminho": r["caminho"],
                            "custo": r["custo"]
                        }

            if melhor is None:
                break

            id_drone = melhor["drone"]
            planos[id_drone] = melhor

            del livres[id_drone]
            alvos.remove(melhor["alvo"])

        return planos, livres
    
    def atribuir_intercetores(self, ambiente, livres, saidas_reservadas=()):
        planos = {}
        saidas_guardadas = set(saidas_reservadas)

        for alvo, posicao in sorted(self.conhecimento.items()):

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

            melhor = None

            for id_drone, drone in sorted(livres.items()):
                # r = a_estrela(
                #     ambiente,
                #     drone.posicao,
                #     saida,
                #     drone.velocidade
                # )
                r = self.procurar_percurso(
                    ambiente, drone.posicao, saida, drone.velocidade
                )

                if not r["sucesso"]:
                    continue

                if r["custo"] > tempo_intruso:
                    continue

                if melhor is None or r["custo"] < melhor["custo"]:
                    melhor = {
                        "drone": id_drone,
                        "tipo": "intercetar",
                        "alvo": alvo,
                        "destino": saida,
                        "caminho": r["caminho"],
                        "custo": r["custo"]
                    }

            if melhor is not None:
                id_drone = melhor["drone"]
                planos[id_drone] = melhor
                saidas_guardadas.add(saida)
                del livres[id_drone]

        return planos    

    def decidir_todos(self, ambiente, drones, em_transito=()):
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

        # Atribuir perseguidores
        perseguidores, livres = self.atribuir_perseguidores(
            ambiente, drones, alvos_reservados
        )

        planos.update(perseguidores)

        # Atribuir intercetores
        intercetores = self.atribuir_intercetores(
            ambiente, livres, saidas_reservadas
        )

        planos.update(intercetores)

        # Guardar as tarefas atuais
        self.planos = planos

        return {d.id: planos.get(d.id) for d in drones}
