# MOTOR DE SIMULAÇÃO
# Executa uma missão por passos de tempo discretos.
#
# Cada passo resolve encontros, planeia tarefas e recargas, inicia travessias,
# contabiliza energia, aplica eventos e resolve as chegadas e capturas.

import json
import math
import random
import re

from ambiente import Ambiente
from agentes import Drone, Intruso
from patrulha import ReservasPatrulha, circuito_perimetral, destino_explorador, ordem_patrulha
from procura import custo_aresta, a_estrela, rota_recarga
from coordenacao import (CoordenacaoCooperativa, PerseguicaoDireta, posicao_observada,
                         saltos_ate, travessias_previstas)


# Cores
AZUL = "\033[34m"
VERMELHO = "\033[31m"
LARANJA = "\033[38;2;255;140;0m"
AMARELO = "\033[33m"
VERDE = "\033[32m"
ROXO = "\033[35m"
VERDE_ESCURO = "\033[38;2;0;100;0m"
AMARELO_FORTE = "\033[1;93m"
CINZENTO = "\033[90m"
DESTAQUE = "\033[30;103m"
VERMELHO_FORTE = "\033[1;91m"
VERDE_FORTE = "\033[1;92m"
AZUL_CLARO = "\033[1;96m"
FUNDO_DOURADO = "\033[48;2;220;170;0m"
BRANCO = "\033[97m"
FUNDO_VERDE = "\033[102m"
FUNDO_VERMELHO = "\033[48;2;139;0;0m"
RESET = "\033[0m"


def imprimir_mapa(ambiente, drones, intrusos, bens, saidas, recargas, movimentos, nos_a_carregar, nos_com_recolha,
                  intrusos_com_bens=(), drones_sem_energia=(), arestas_com_captura=()):
    captura = f"{FUNDO_VERDE}{BRANCO}CAPT{RESET}"

    nos_sem_energia = {
        no for no, ids in drones.items()
        if all(id_drone in drones_sem_energia for id_drone in ids)
    }

    avariadas = {e["local"] for e in ambiente.estacoes.values() if not e["disponivel"]}

    def destacar(no, texto, cor_normal=""):
        fundo = ""
        if no in nos_sem_energia and no not in intrusos:
            if texto.startswith("|"):
                return f"{AZUL}|{VERDE_ESCURO}{texto[1:-1]}{AZUL}|{RESET}"
            return f"{AZUL}{texto}{RESET}"
        elif no in drones and no in intrusos and no not in nos_sem_energia:
            cor = BRANCO
            fundo = FUNDO_VERDE
        elif no in intrusos and no in saidas:
            cor = BRANCO
            fundo = FUNDO_VERMELHO
        elif no in drones and no in nos_a_carregar:
            cor = AZUL_CLARO
        elif no in nos_com_recolha:
            cor = BRANCO
            fundo = FUNDO_DOURADO
        elif no in drones and no not in nos_sem_energia:
            cor = AZUL
        elif no in intrusos and intrusos[no][0] in intrusos_com_bens:
            cor = LARANJA
        elif no in intrusos:
            cor = VERMELHO
        elif no in bens:
            cor = AMARELO
        elif no in saidas:
            cor = VERDE
        else:
            if cor_normal:
                return (
                    f"{texto[0]}"
                    f"{cor_normal}{texto[1:-1]}{RESET}"
                    f"{texto[-1]}"
                )
            return texto
        return f"{fundo}{cor}{texto}{RESET}"


    letras_impressas = set()

    agentes_nas_arestas = {}

    for id_agente, movimento in movimentos.items(): # ciclo para identificar quais agentes estão a atravessar cada aresta
        aresta = frozenset((movimento["origem"], movimento["destino"]))
        agentes_nas_arestas.setdefault(aresta, []).append(id_agente) # lista de agentes a atravessar a mesma aresta

    primeira_letra = next(iter(ambiente.grafo))[0]
    colunas = [no[1:] for no in ambiente.grafo
               if no[0] == primeira_letra]
    print("    " + "      ".join(f"{numero:^5}" for numero in colunas))

    for i in ambiente.grafo:
        letra = i[0]

        if letra not in letras_impressas:
            nos_linha = [no for no in ambiente.grafo if no[0] == letra]

            print("   " + "     ".join(
                destacar(no, "┌────┐") for no in nos_linha
            ))
            print(f"{letra}  ", end="")
            anterior = None

            # Ligações horizontais
            for j in ambiente.grafo:
                if j[0] == letra:

                    if anterior is not None:
                        chave = frozenset((anterior, j))

                        if chave in arestas_com_captura:
                            print(captura + " ", end="")
                        elif chave in agentes_nas_arestas:
                            agentes = agentes_nas_arestas[chave]
                            etiqueta = agentes[0]
                            if len(agentes) > 1:
                                etiqueta += "+"

                            cor = (LARANJA if agentes[0] in intrusos_com_bens
                                   else AZUL if etiqueta.startswith("D") else VERMELHO)
                            print(f"{cor}{etiqueta:^5}{RESET}", end="")
                        elif chave in ambiente.portas:
                            comprimento = ambiente.grafo[anterior][j] # Comprimento da aresta entre os nós
                            if ambiente.portas[chave]:
                                print(f"{VERDE} ─{comprimento}─ {RESET}", end="")
                            else:
                                print(f"{VERMELHO} X{comprimento}  {RESET}", end="")
                        elif chave in ambiente.barreiras:
                            comprimento = ambiente.grafo[anterior][j] # Comprimento da aresta entre os nós
                            if ambiente.barreira_ativa(chave):
                                print(f"{AMARELO} X{comprimento}  {RESET}", end="")
                            else:
                                print(f"{AMARELO} ─{comprimento}─ {RESET}", end="")
                        elif j in ambiente.grafo[anterior]:
                            comprimento = ambiente.grafo[anterior][j] # Comprimento da aresta entre os nós
                            print(f"{CINZENTO} ─{comprimento}─ {RESET}", end="")
                        else:
                            print("     ", end="")

                    # Imprimir intervenientes no nó ou simplesmente o nó vazio
                    if j in drones and j in intrusos and j not in nos_sem_energia:
                        etiqueta, cor = "CAPT", BRANCO
                    elif j in intrusos and j in saidas:
                        etiqueta, cor = "FUGA", BRANCO
                    elif j in intrusos and j in nos_com_recolha:
                        etiqueta, cor = "RECL", AMARELO
                    elif j in drones and j not in intrusos:
                        etiqueta = drones[j][0]
                        if len(drones[j]) > 1:
                            etiqueta += "+"
                        cor = AZUL
                    elif j in intrusos:
                        etiqueta = intrusos[j][0]
                        if len(intrusos[j]) > 1:
                            etiqueta += "+"
                        cor = VERMELHO
                    elif j in bens:
                        etiqueta, cor = "B", AMARELO
                    elif j in saidas:
                        etiqueta, cor = "S", VERDE
                    elif j in recargas:
                        etiqueta, cor = "R", VERMELHO if j in avariadas else AZUL_CLARO
                    else:
                        etiqueta, cor = "", ""

                    celula = destacar(j, f"|{etiqueta:^4}|", cor)
                    if j in avariadas and etiqueta != "R":
                        # Sinalizar a avaria mesmo com o drone em cima do posto.
                        antes, _, depois = celula.rpartition("|")
                        celula = f"{antes}{RESET}{VERMELHO}R{RESET}{depois}"
                    print(celula, end="")


                    anterior = j

            print(" ")
            print("   " + "     ".join(
                destacar(no, "└────┘") for no in nos_linha
            ))
            letras_impressas.add(letra)

            # Ligações verticais
            if letra != "F": # NOTA: NESTE MOMENTO ISTO SUPÕE QUE A ÚLTIMA LETRA É "F" !!!!!!!!!!!!!!! Alterar depois!!!!!
                print("   ", end="")
                for j in ambiente.grafo:
                    if j[0] == letra:

                        letra_seguinte = chr(ord(j[0]) + 1) # Próxima letra para verificar ligação vertical
                        no_baixo = letra_seguinte + j[1:]

                        chave = frozenset((j, no_baixo))

                        if chave in arestas_com_captura:
                            print(" " + captura, end="")
                        elif chave in agentes_nas_arestas:
                            agentes = agentes_nas_arestas[chave]
                            etiqueta = agentes[0]
                            if len(agentes) > 1:
                                etiqueta += "+"

                            cor = (LARANJA if agentes[0] in intrusos_com_bens
                                   else AZUL if etiqueta.startswith("D") else VERMELHO)
                            print(f"{cor}{etiqueta:^5}{RESET}", end="")

                        elif chave in ambiente.portas:
                            comprimento = ambiente.grafo[j][no_baixo] # Comprimento da aresta entre os nós
                            if ambiente.portas[chave]:
                                print(f"   {VERDE}│{comprimento}{RESET}", end="")
                            else:
                                print(f"   {VERMELHO}X{comprimento}{RESET}", end="")
                        elif chave in ambiente.barreiras:
                            comprimento = ambiente.grafo[j][no_baixo] # Comprimento da aresta entre os nós
                            if ambiente.barreira_ativa(chave):
                                print(f"   {AMARELO}X{comprimento}{RESET}", end="")
                            else:
                                print(f"   {AMARELO}|{comprimento}{RESET}", end="")

                        elif no_baixo in ambiente.grafo[j]:
                            comprimento = ambiente.grafo[j][no_baixo] # Comprimento da aresta entre os nós
                            print(f"   {CINZENTO}│{comprimento}{RESET}", end="")
                        else:
                            print("     ", end="")

                        print("      ", end="")

                print(" ")


class AmbienteSemZonas:
    # "Vista" do ambiente para o intruso cauteloso: igual ao ambiente real, mas os nós
    # perigosos (perto de drones) não podem ser atravessados. Não altera o ambiente real.
    def __init__(self, ambiente, proibidos):
        self.grafo = ambiente.grafo          # a heurística do A* usa o grafo completo
        self._ambiente = ambiente
        self._proibidos = proibidos

    def vizinhos(self, local):
        return {v: c for v, c in self._ambiente.vizinhos(local).items()
                if v not in self._proibidos}


class Simulacao:
    def __init__(self, ambiente, drones, intrusos, duracao_maxima=100, perseguicao=True, eventos=(),
                 estrategia=None, margem_recarga=0.10, duracao_barreira=5,
                 intervalo_barreira=10, consumo_barreira=5):
        self.ambiente = ambiente

        # Dicionários id -> objeto, guardados por ordem de id (desempate da Fase 1)
        self.drones = {d.id: d for d in sorted(drones, key=lambda d: d.id)}
        self.intrusos = {i.id: i for i in sorted(intrusos, key=lambda i: i.id)}

        for drone in self.drones.values():
            if drone.bem_atribuido is not None and drone.bem_atribuido not in ambiente.bens:
                raise ValueError(f"{drone.id}: o bem {drone.bem_atribuido} não existe no cenário.")

        repetidos = set(self.drones) & set(self.intrusos)
        if repetidos:
            raise ValueError(f"Identificadores repetidos: {sorted(repetidos)}")

        if not 0 <= margem_recarga < 1:
            raise ValueError("A margem de recarga deve estar entre 0 e 1 (exclusivo).")
        self.margem_recarga = margem_recarga
        if type(duracao_barreira) is not int or duracao_barreira < 1:
            raise ValueError("A duração da barreira deve ser um inteiro positivo.")
        if type(intervalo_barreira) is not int or intervalo_barreira < 0:
            raise ValueError("O intervalo entre ativações deve ser um inteiro não negativo.")
        if (type(consumo_barreira) not in (int, float) or
                not math.isfinite(consumo_barreira) or consumo_barreira < 0):
            raise ValueError("O consumo da barreira deve ser finito e não negativo.")
        self.prever_barreiras = False
        self.proposta_barreira = None
        self.duracao_barreira = duracao_barreira
        self.intervalo_barreira = intervalo_barreira
        self.consumo_barreira = consumo_barreira
        self.duracao_maxima = duracao_maxima
        self.tempo = 0
        # None distingue um nó nunca observado de um nó visto no instante zero.
        self.ultima_observacao = dict.fromkeys(ambiente.grafo, None)
        self.entradas = None

        # Estado do movimento de cada agente (drone OU intruso), indexado por id:
        #   movimentos[id] = {"origem", "destino", "tempo_restante"}  -> está a atravessar uma aresta
        #   percursos[id]  = [nó, nó, ...]                            -> nós que faltam visitar
        self.movimentos = {}
        self.capturas_nas_arestas = {}  # ID do intruso -> aresta, apenas no passo da captura
        self.percursos = {}
        self.exercicio_procura = False

        # Registo de acontecimentos: lista de (tempo, texto). Útil para testes e relatório.
        self.registo = []

        # Agentes que estão parados porque a próxima aresta está bloqueada
        # (serve para registar o bloqueio uma só vez e, mais tarde, disparar replaneamento)
        self.bloqueados = set()



        # Estratégia de coordenação dos drones
        #false = os drones so seguem percursos dados a mao (util nos testes)
        if perseguicao:
            self.estrategia = estrategia if estrategia is not None else PerseguicaoDireta()
        else:
            self.estrategia = None
        
        # Ignorar eventos de barreira de cenários antigos. Só os drones as controlam.
        self.eventos = sorted((e for e in eventos if e["tipo"] != "barreira"),
                              key=lambda e: e["tempo"])
        self.alteracoes_do_passo = []

    # ------------------------------------------------------------------
    # Construção a partir de um cenário JSON
    # ------------------------------------------------------------------
    @classmethod
    def carregar(cls, caminho, estrategia=None, semente=None):
        # semente=None: o cenário tal como está no JSON (comportamento de sempre).
        # semente=N:    cada intruso entra por um ponto e num instante sorteados
        #               (mesma semente -> mesma situação; ver sortear_entradas).
        with open(caminho, encoding="utf-8") as ficheiro:
            dados = json.load(ficheiro)
        return cls.de_dados(dados, estrategia, semente)

    @classmethod
    def de_dados(cls, dados, estrategia=None, semente=None):
        """Usa a mesma construção para ficheiros e cenários em memória."""
        ambiente = Ambiente.de_dados(dados)
        drones = [
            Drone(
                id=d["id"], posicao=d["posicao"], velocidade=d["velocidade"],
                energia_atual=d["energia_atual"], energia_max=d["energia_max"],
                consumo_movimento=d["consumo_movimento"], consumo_parado=d["consumo_parado"],
                taxa_recarga=d["taxa_recarga"], custo_ativacao=d["custo_ativacao"],
                custo_voo=d["custo_voo"], custo_parado=d["custo_parado"],
                custo_recarga=d["custo_recarga"],
                alcance_deteccao=d.get("alcance_deteccao", 2),
                perfil=d.get("perfil", "sentinela"),
                bem_atribuido=d.get("bem_atribuido"),
                raio_patrulha=d.get("raio_patrulha", 2),
            )
            for d in dados["drones"]
        ]

        intrusos = [
            Intruso(
                id=i["id"], posicao=i["posicao"], velocidade=i["velocidade"],
                perfil=i["perfil"], tempo_entrada=i.get("tempo_entrada", 0),
                alcance_deteccao=i.get("alcance_deteccao", 2)
            )
            for i in dados["intrusos"]
        ]

        duracao = dados["parametros"].get("duracao_maxima") or 100
        
        eventos = dados.get("eventos", [])
        sim = cls(ambiente, drones, intrusos, duracao, eventos=eventos, estrategia=estrategia,
                  margem_recarga=dados["parametros"].get("margem_recarga", 0.10),
                  duracao_barreira=dados["parametros"].get("duracao_barreira", 5),
                  intervalo_barreira=dados["parametros"].get("intervalo_barreira", 10),
                  consumo_barreira=dados["parametros"].get("consumo_barreira", 5))
        sim.prever_barreiras = dados["parametros"].get("prever_barreiras", False)
        sim.entradas = dados.get("entradas")
        sim.exercicio_procura = dados["parametros"].get("exercicio_procura", False)
        if sim.exercicio_procura:
            if len(drones) != 1 or len(intrusos) != 1 or eventos or intrusos[0].tempo_entrada:
                raise ValueError("O exercício exige um drone, um intruso presente desde o início e nenhum evento.")
        elif semente is not None:
            sim.aplicar_entradas(sim.sortear_entradas(sim.entradas_validas(), semente))
        return sim

    def entradas_validas(self, distancia_minima=3):
        """Locais de entrada no mapa inicial, sem saídas, bens ou drones próximos."""
        locais = set(self.ambiente.grafo) - self.ambiente.saidas
        if self.entradas:
            locais.intersection_update(self.entradas)
        locais.difference_update(b["local"] for b in self.ambiente.bens.values())
        for drone in self.drones.values():
            locais.difference_update(saltos_ate(self.ambiente, drone.posicao, distancia_minima - 1))
        return locais

    def sortear_entradas(self, locais, semente, atraso_maximo=5):
        """Sorteia uma vez por semente, com posições e tempos indexados pelo ID."""
        rng = random.Random(semente)
        locais = sorted(set(locais) - self.ambiente.saidas)
        agentes = list(self.intrusos.values())
        if not locais:
            # Num mapa pequeno, manter as posições originais e sortear só o atraso.
            ocupados = {d.posicao for d in self.drones.values()}
            ocupados.update(b["local"] for b in self.ambiente.bens.values())
            if any(i.posicao in ocupados or i.posicao in self.ambiente.saidas for i in agentes):
                raise ValueError("Não há entradas válidas para os intrusos.")
            posicoes = [i.posicao for i in agentes]
        elif len(locais) >= len(agentes):
            posicoes = rng.sample(locais, len(agentes))
        else:
            posicoes = [rng.choice(locais) for _ in agentes]
        return {i.id: (pos, i.tempo_entrada + rng.randint(0, atraso_maximo))
                for i, pos in zip(agentes, posicoes)}

    def aplicar_entradas(self, entradas):
        for ident, intruso in self.intrusos.items():
            intruso.posicao, intruso.tempo_entrada = entradas[ident]

    # ------------------------------------------------------------------
    # Consultas auxiliares
    # ------------------------------------------------------------------
    def agente(self, id_agente):
        # Devolve o drone ou o intruso com esse id
        if id_agente in self.drones:
            return self.drones[id_agente]
        if id_agente in self.intrusos:
            return self.intrusos[id_agente]
        raise ValueError(f"Agente desconhecido: {id_agente}")

    def _pode_mover(self, id_agente):
        # Os intrusos só se movem enquanto estão ativos
        # (um capturado ou fugido já não se mexe).
        if id_agente in self.intrusos:
            return self.intrusos[id_agente].estado == "ativo"
        return self.drones[id_agente].estado in ("disponivel", "a_regressar")

    def ponto_de_decisao(self, id_agente):
        # Nó onde o agente poderá voltar a decidir: se está a meio de uma aresta,
        # é o destino dessa aresta (não se pode mudar de ideias a meio do corredor);
        # caso contrário, é a posição atual.
        if id_agente in self.movimentos:
            return self.movimentos[id_agente]["destino"]
        return self.agente(id_agente).posicao

    def terminou(self):
        # Condições de fim (Fase 1, 2.º tópico):
        #   - todos os intrusos resolvidos (nenhum "ativo"), ou
        #   - atingido o limite de tempo.
        if self.tempo >= self.duracao_maxima:
            return True
        return not any(i.estado == "ativo" for i in self.intrusos.values())

    # ------------------------------------------------------------------
    # Percursos e movimento
    # ------------------------------------------------------------------
    def atribuir_percurso(self, id_agente, caminho):
        # 'caminho' tem o formato devolvido por bfs/a_estrela: ["A2", "B2", "C2", ...]
        # O primeiro nó tem de ser o ponto de decisão do agente.
        self.agente(id_agente)   # valida o id
        if not caminho:
            raise ValueError("Caminho vazio")
        if caminho[0] != self.ponto_de_decisao(id_agente):
            raise ValueError(
                f"{id_agente}: o caminho começa em {caminho[0]} "
                f"mas o agente decide em {self.ponto_de_decisao(id_agente)}"
            )

        # INVARIANTE: enquanto o agente está em trânsito, percurso[0] é o destino da
        # travessia em curso (é esse nó que _avancar_travessias remove à chegada).
        #   - em trânsito: caminho[0] JÁ é esse destino -> guardar o caminho todo
        #   - parado:      caminho[0] é a posição atual   -> guardar só o que falta
        # (list(...) faz uma cópia: não alteramos a lista do chamador)
        if id_agente in self.movimentos:
            self.percursos[id_agente] = list(caminho)
        else:
            self.percursos[id_agente] = list(caminho[1:])

    def _tentar_iniciar(self, id_agente):
        # Se o agente está parado num nó e tem percurso, começa a próxima travessia.
        # Devolve True se começou, False caso contrário.
        if id_agente in self.movimentos or not self._pode_mover(id_agente):
            return False

        percurso = self.percursos.get(id_agente)
        if not percurso:
            return False

        agente = self.agente(id_agente)
        origem, destino = agente.posicao, percurso[0]
        mapa = self.ambiente.mapa_voo() if id_agente in self.drones else self.ambiente
        vizinhos = mapa.vizinhos(origem)

        if destino not in vizinhos:
            # Uma porta fechada impede a partida de todos. Uma barreira só impede intrusos.
            if id_agente not in self.bloqueados:
                self.bloqueados.add(id_agente)
                self.registo.append((self.tempo, f"{id_agente} bloqueado em {origem}: {origem}->{destino} indisponível"))
            return False

        self.bloqueados.discard(id_agente)
        
        #drones so entram na aresta se tiverem energia para atravessar a aresta toda
        if id_agente in self.drones:
            gasto = vizinhos[destino] * agente.consumo_movimento
            if agente.energia_atual < gasto:
                self._ficar_sem_energia(agente, f"nao tem energia para {origem} -> {destino}")
                return False
            agente.gastar_energia(gasto)
            agente.foi_ativado = True
        
        duracao = custo_aresta(vizinhos[destino], agente.velocidade)   # ceil(comprimento / velocidade)
        self.movimentos[id_agente] = {"origem": origem, "destino": destino, "tempo_restante": duracao}
        return True

    def _avancar_travessias(self):
        # Passo 3: cada travessia em curso gasta uma unidade de tempo.
        chegaram = []
        for id_agente in sorted(self.movimentos):
            movimento = self.movimentos[id_agente]
            movimento["tempo_restante"] -= 1

            if movimento["tempo_restante"] <= 0:
                self.agente(id_agente).posicao = movimento["destino"]
                del self.movimentos[id_agente]
                self.percursos[id_agente].pop(0)    # este nó já foi visitado
                chegaram.append(id_agente)
                self.registo.append((self.tempo, f"{id_agente} chegou a {movimento['destino']}"))

                if not self.percursos[id_agente]:
                    self.registo.append((self.tempo, f"{id_agente} terminou o percurso"))
        return chegaram

    def _iniciar_travessias(self):
        # Passo 4: todos os agentes parados com percurso pendente tentam avançar.
        for id_agente in sorted(list(self.drones) + list(self.intrusos)):
            self._tentar_iniciar(id_agente)


    def _rota_disponivel(self, drone, origem):
        reservadas = {d.estacao_reservada for d in self.drones.values() if d is not drone}
        livres = [ident for ident, e in self.ambiente.estacoes.items()
                  if e["disponivel"] and e["drone_a_carregar"] is None
                  and ident not in reservadas]
        return rota_recarga(self.ambiente, origem, drone.consumo_movimento, livres)

    def _regresso_com_espera(self, drone, origem):
        # Sem posto livre, estimar também o consumo enquanto o outro drone
        # termina o regresso e a carga. Esta previsão não cria uma segunda reserva.
        custos = []
        for outro in self.drones.values():
            posto = outro.estacao_reservada
            if posto is None or outro.taxa_recarga <= 0 or not self.ambiente.estacoes[posto]["disponivel"]:
                continue
            rota = rota_recarga(self.ambiente, origem, drone.consumo_movimento, [posto])
            if rota is None:
                continue
            if outro.estado == "a_carregar":
                espera = math.ceil((outro.energia_max - outro.energia_atual) / outro.taxa_recarga)
            else:
                # Estimativa conservadora: percurso restante e uma carga completa.
                caminho = [outro.posicao] + self.percursos[outro.id]
                espera = math.ceil(outro.energia_max / outro.taxa_recarga)
                for u, v in zip(caminho, caminho[1:]):
                    espera += custo_aresta(self.ambiente.grafo[u][v], outro.velocidade)
            custos.append(rota[0] + espera * drone.consumo_parado)
        return min(custos, default=math.inf)

    def _energia_necessaria(self, drone, ativar=False):
        # Sem postos no cenário mantém-se o modelo de autonomia limitada.
        percurso = self.percursos.get(drone.id)
        vizinhos = self.ambiente.mapa_voo().vizinhos(drone.posicao)
        if percurso and percurso[0] in vizinhos:
            proximo = percurso[0]
            gasto = vizinhos[proximo] * drone.consumo_movimento
        else:
            proximo = drone.posicao
            gasto = drone.consumo_parado if drone.foi_ativado or ativar else 0
            if not ativar and drone.energia_atual == drone.energia_max and not gasto:
                return 0
        if not self.ambiente.estacoes:
            return gasto
        rota = self._rota_disponivel(drone, proximo)
        margem = drone.energia_max * self.margem_recarga
        regresso = rota[0] if rota else self._regresso_com_espera(drone, proximo)
        return gasto + regresso + margem

    def _precisa_recarga(self, drone):
        return bool(self.ambiente.estacoes) and drone.energia_atual < self._energia_necessaria(drone)

    def _iniciar_recarga(self, drone):
        posto = drone.estacao_reservada
        if not self.ambiente.ocupar_estacao(posto, drone.id):
            drone.estacao_reservada = None
            return
        drone.estado = "a_carregar"
        drone.tarefa = f"a carregar: {posto}"
        drone.foi_ativado = True
        drone.numero_recargas += 1
        self.registo.append((self.tempo, f"{drone.id} iniciou a recarga em {posto}"))

    def _cancelar_tarefa_drone(self, drone):
        """Libertar o drone sem apagar o conhecimento do alvo para o resto da equipa."""
        drone.alvo = None
        drone.destino_patrulha = None
        drone.tarefa = None
        self.bloqueados.discard(drone.id)
        if isinstance(self.estrategia, CoordenacaoCooperativa):
            self.estrategia.planos.pop(drone.id, None)
        # Nunca interromper uma travessia já iniciada.
        movimento = self.movimentos.get(drone.id)
        self.percursos[drone.id] = [movimento["destino"]] if movimento else []

    def _regressar(self, drone):
        # Recalcula a cada nó, incluindo depois de alterações no mapa.
        self._cancelar_tarefa_drone(drone)
        rota = self._rota_disponivel(drone, drone.posicao)
        if rota is None or rota[0] > drone.energia_atual:
            drone.estacao_reservada = None
            drone.estado = "aguarda_recarga"
            drone.tarefa = "aguarda estação acessível"
            return
        _, posto, caminho = rota
        if len(caminho) == 1 and drone.energia_atual >= drone.energia_max:
            # Mesmo com bateria cheia esta tarefa excede a autonomia segura.
            self.percursos[drone.id] = []
            drone.estacao_reservada = None
            drone.estado = "disponivel"
            drone.tarefa = "sem percurso seguro"
            return
        if drone.estacao_reservada != posto:
            self.registo.append((self.tempo, f"{drone.id} reservou {posto} para recarga"))
        drone.estacao_reservada = posto
        drone.estado = "a_regressar"
        drone.tarefa = f"regresso: {posto}"
        self.atribuir_percurso(drone.id, caminho)
        if len(caminho) == 1:
            self._iniciar_recarga(drone)

    def _preparar_recargas(self):
        for drone in self.drones.values():
            if drone.id in self.movimentos:
                continue
            if drone.estado == "a_carregar":
                posto = drone.estacao_reservada
                if self.ambiente.estacoes[posto]["disponivel"]:
                    continue
                self._cancelar_reserva(drone)
            # Um drone que já pediu recarga tenta reservar antes de aceitar outro alvo.
            if drone.estado in ("a_regressar", "aguarda_recarga"):
                self._regressar(drone)

    def _limpar_alvos_invalidos(self):
        if self.estrategia is None:
            return
        for drone in self.drones.values():
            if drone.alvo is None or drone.alvo in self.estrategia.conhecimento:
                continue
            self._cancelar_tarefa_drone(drone)

    def _drones_disponiveis_no_no(self):
        return [d for d in self.drones.values()
                if d.estado == "disponivel" and d.id not in self.movimentos]

    def _registar_observacoes(self):
        """Atualiza a cobertura da equipa sem apagar observações anteriores."""
        voo = self.ambiente.mapa_voo()
        for drone in self._drones_disponiveis_no_no():
            drone.ultima_visita[drone.posicao] = self.tempo
            visiveis = saltos_ate(voo, drone.posicao, drone.alcance_deteccao)
            for no in visiveis:
                self.ultima_observacao[no] = self.tempo

    def _planear_sentinela(self, drone):
        """Sem missão, vigiar o posto inicial ou regressar até ele."""
        posto = drone.posicao_inicial
        if drone.posicao == posto:
            drone.tarefa = f"vigia {posto}"
            self.percursos[drone.id] = []
            return

        # Manter a rota evita que a DFS mude de ramo a cada passo.
        percurso = self.percursos.get(drone.id, [])
        if (percurso and percurso[-1] == posto
                and percurso[0] in self.ambiente.mapa_voo().vizinhos(drone.posicao)):
            drone.tarefa = f"volta a {posto}"
            return

        rota = self.estrategia.procurar_percurso(
            self.ambiente, drone.posicao, posto, drone.velocidade)
        if not rota["sucesso"]:
            self.percursos[drone.id] = []
            drone.tarefa = f"sem rota para {posto}"
            return

        drone.tarefa = f"volta a {posto}"
        self.atribuir_percurso(drone.id, rota["caminho"])

    def _zona_guarda(self, drone, voo):
        """Escolher outro bem apenas quando o anterior deixou de estar disponível."""
        bens = self.ambiente.bens
        if drone.bem_atribuido is None or not bens[drone.bem_atribuido]["disponivel"]:
            distancias = saltos_ate(voo, drone.posicao, len(voo.grafo))
            candidatos = [(distancias[b["local"]], ident) for ident, b in bens.items()
                          if b["disponivel"] and b["local"] in distancias]
            novo = min(candidatos)[1] if candidatos else None
            if novo != drone.bem_atribuido:
                drone.bem_atribuido = novo
                drone.destino_patrulha = None
                msg = f"passou a proteger {novo}" if novo else "ficou sem bem acessível"
                self.registo.append((self.tempo, f"{drone.id} {msg}"))
            if novo is None:
                # Sem bens, aplicar a mesma regra de cobertura a todo o mapa acessível.
                return set(distancias) if not any(b["disponivel"] for b in bens.values()) else set()

        centro = bens[drone.bem_atribuido]["local"]
        return set(saltos_ate(voo, centro, drone.raio_patrulha))

    def _planear_perimetral(self, drone, voo, zona, reservas):
        """Seguir o circuito ou regressar ao ponto de entrada mais próximo."""
        centro = self.ambiente.bens[drone.bem_atribuido]["local"]
        fechadas = frozenset(k for k, aberta in voo.portas.items() if not aberta)
        configuracao = (centro, drone.raio_patrulha, fechadas)
        if drone.configuracao_circuito != configuracao:
            drone.configuracao_circuito = configuracao
            drone.circuito = circuito_perimetral(voo, centro, zona)
            drone.destino_patrulha = None
            if not drone.circuito:
                self.registo.append((self.tempo, f"{drone.id} sem circuito, patrulha por cobertura"))

        ciclo = drone.circuito
        if not ciclo:
            return False
        if drone.posicao in ciclo:
            indice = ciclo.index(drone.posicao)
            # Manter a volta completa para a opção Rotas da interface.
            caminho = ciclo[indice:] + ciclo[:indice + 1]
            destino = caminho[1]
            if destino in reservas.destinos:
                # Espaçar duas rondas sem inverter o sentido do circuito.
                drone.destino_patrulha = None
                drone.tarefa = f"vigia {drone.posicao}"
                self.percursos[drone.id] = []
                return True
        else:
            # Ao retomar a ronda, minimizar o tempo de chegada. Evitar o centro
            # sempre que exista outro acesso ao circuito.
            mapa = voo if drone.posicao == centro else voo.restringir_zona(set(voo.grafo) - {centro})
            entradas = set(ciclo) - reservas.destinos or set(ciclo)
            rota = self.estrategia.procurar_percurso(mapa, drone.posicao, entradas,
                                                    drone.velocidade, algoritmo="ucs")
            if not rota["sucesso"] and mapa is not voo:
                rota = self.estrategia.procurar_percurso(voo, drone.posicao, entradas,
                                                        drone.velocidade, algoritmo="ucs")
            if not rota["sucesso"]:
                return False
            caminho = rota["caminho"]
            destino = caminho[-1]

        drone.destino_patrulha = destino
        drone.tarefa = f"ronda {drone.bem_atribuido} → {destino}"
        self.atribuir_percurso(drone.id, caminho)
        return True

    def _planear_explorador(self, drone, reservas):
        percurso = self.percursos.get(drone.id, [])
        if (percurso and percurso[-1] == drone.destino_patrulha
                and not reservas.redundante(self.ambiente, drone, percurso[-1])):
            voo = self.ambiente.mapa_voo()
            if all(v in voo.vizinhos(u) for u, v in zip([drone.posicao] + percurso, percurso)):
                return

        self.percursos[drone.id] = []
        destino = destino_explorador(self.ambiente, drone, self.ultima_observacao, self.tempo, reservas)
        drone.destino_patrulha = destino
        if destino is None:
            drone.tarefa = f"vigia {drone.posicao}"
            return

        rota = self.estrategia.procurar_percurso(
            self.ambiente, drone.posicao, destino, drone.velocidade)
        drone.tarefa = f"explora → {destino}"
        self.atribuir_percurso(drone.id, rota["caminho"])

    def _planear_guarda(self, drone, reservas=None):
        reservas = reservas or ReservasPatrulha()
        voo = self.ambiente.mapa_voo()
        zona = self._zona_guarda(drone, voo)
        if drone.perfil == "perimetral":
            if drone.bem_atribuido is None:
                drone.circuito = []
                drone.configuracao_circuito = None
            elif self._planear_perimetral(drone, voo, zona, reservas):
                return
        if drone.bem_atribuido is None and zona:
            self._planear_explorador(drone, reservas)
            return
        dentro = drone.posicao in zona
        percurso = self.percursos.get(drone.id, [])
        # Conservar o destino até à chegada, salvo alteração da zona ou da rota.
        if (percurso and percurso[-1] == drone.destino_patrulha
                and percurso[-1] not in reservas.destinos
                and percurso[-1] in zona and (not dentro or zona.issuperset(percurso))
                and percurso[0] in voo.vizinhos(drone.posicao)):
            return

        drone.destino_patrulha = None
        self.percursos[drone.id] = []
        if not zona:
            drone.tarefa = "aguarda bem acessível"
            return
        opcoes = zona - reservas.destinos - {drone.posicao}
        if dentro and not opcoes:
            drone.tarefa = f"vigia {drone.bem_atribuido or drone.posicao}"
            return

        if dentro:
            def prioridade(no):
                visto = self.ultima_observacao[no]
                return (no in reservas.cobertos, visto if visto is not None else -1,
                        drone.ultima_visita.get(no, -1), no)

            objetivo = min(opcoes, key=prioridade)
            mapa = voo.restringir_zona(zona)
        else:
            # Ao regressar de outra tarefa, basta alcançar a primeira entrada na zona.
            objetivo = opcoes or zona
            mapa = voo

        rota = self.estrategia.procurar_percurso(mapa, drone.posicao, objetivo, drone.velocidade)
        if not rota["sucesso"]:
            drone.tarefa = f"sem rota para {drone.bem_atribuido}"
            return
        drone.destino_patrulha = rota["caminho"][-1]
        drone.tarefa = f"guarda {drone.bem_atribuido} → {drone.destino_patrulha}"
        self.atribuir_percurso(drone.id, rota["caminho"])

    def _atualizar_perseguicao(self):
        # No exercício, manter a rota inicial. Recomeçar a DFS em cada nó pode criar ciclos.
        if self.exercicio_procura and (self.tempo > 0 or self.percursos):
            return
        drones_parados = self._drones_disponiveis_no_no()
        if self.estrategia is None:
            for drone in drones_parados:
                if self._precisa_recarga(drone):
                    self._regressar(drone)
            return

        intrusos_pendentes = [
            intruso for id_intruso, intruso in self.intrusos.items()
            if intruso.tempo_entrada <= self.tempo
            and intruso.estado == "ativo"
        ]

        detetados = self.estrategia.atualizar_conhecimento(
            self.ambiente,
            drones_parados,
            intrusos_pendentes,
            em_transito=self.movimentos
        )
        self._limpar_alvos_invalidos()

        for id_intruso, posicao in detetados.items():
            intruso = self.intrusos[id_intruso]

            if intruso.primeira_detecao is None:
                intruso.primeira_detecao = self.tempo
                self.registo.append((
                    self.tempo,
                    f"{id_intruso} detetado pela primeira vez em {posicao}"
                ))

        # Os planos deste passo já devem considerar as ligações reabertas.
        if isinstance(self.estrategia, CoordenacaoCooperativa) and self.estrategia.controla_barreiras:
            for chave in list(self.ambiente.barreiras_temporarias):
                if self.estrategia.deve_libertar(
                        self.ambiente, chave, detetados, self.tempo, self.movimentos):
                    self._libertar_barreira(chave, "já não atrasa a fuga")

        # Uma reserva pode alterar a estação disponível para outro drone.
        # Redistribuir os alvos de imediato, retirando um drone a cada repetição.
        em_transito = [d.id for d in self.drones.values()
                       if d.id in self.movimentos and d.estado == "disponivel"]
        cooperar = isinstance(self.estrategia, CoordenacaoCooperativa)
        while drones_parados:
            if cooperar:
                planos = self.estrategia.decidir_todos(
                    self.ambiente, drones_parados, em_transito,
                    ultimo_detetado=len(intrusos_pendentes) == 1 and bool(detetados),
                )
            else:
                planos = self.estrategia.decidir_todos(self.ambiente, drones_parados, em_transito)
            # Refazer as reservas quando uma recarga obriga a redistribuir tarefas.
            reservas = ReservasPatrulha()
            if cooperar:
                for ident in em_transito:
                    outro = self.drones[ident]
                    if outro.alvo is None:
                        percurso = self.percursos[ident]
                        destino = outro.destino_patrulha or percurso[-1]
                        # Se uma porta cortar a rota, só contar com a chegada à aresta em curso.
                        if any(not self.ambiente.portas.get(frozenset((u, v)), True)
                               for u, v in zip(percurso, percurso[1:])):
                            destino = percurso[0]
                        reservas.reservar(self.ambiente, outro, destino)

            ordem = sorted(drones_parados, key=ordem_patrulha) if cooperar else drones_parados
            for drone in ordem:
                plano = planos.get(drone.id)
                if plano is not None:
                    tipo = plano.get("tipo", "perseguir")
                    drone.destino_patrulha = None
                    drone.alvo = plano["alvo"]
                    drone.tarefa = f"{tipo}: {drone.alvo}"
                    self.atribuir_percurso(drone.id, plano["caminho"])
                else:
                    drone.alvo = None
                    self.bloqueados.discard(drone.id)
                    if drone.perfil == "sentinela":
                        self._planear_sentinela(drone)
                    elif drone.perfil in ("guarda", "perimetral"):
                        self._planear_guarda(drone, reservas)
                    elif drone.perfil == "explorador":
                        self._planear_explorador(drone, reservas)

                if self._precisa_recarga(drone):
                    self._regressar(drone)
                    drones_parados = [d for d in drones_parados if d is not drone]
                    break
                if cooperar and plano is None:
                    percurso = self.percursos.get(drone.id)
                    destino = drone.destino_patrulha or (percurso[-1] if percurso else drone.posicao)
                    reservas.reservar(self.ambiente, drone, destino)
            else:
                break

        self.proposta_barreira = None
        # Só decidir depois das reservas de recarga e antes de entrar nas arestas.
        if not isinstance(self.estrategia, CoordenacaoCooperativa):
            return
        if not (self.estrategia.controla_barreiras or self.prever_barreiras):
            return
        proposta = self.propor_barreira(detetados)
        if not proposta:
            return
        if self.estrategia.controla_barreiras:
            self.ativar_barreira(proposta["drone"], proposta["origem"],
                                 proposta["destino"], proposta["alvo"])
        else:
            self.proposta_barreira = proposta
            self.proposta_barreira["tempo"] = self.tempo
            self.registo.append((self.tempo, self.texto_proposta()))

    def propor_barreira(self, detetados):
        """Apenas recomenda. Não altera o mapa, a bateria ou os planos de movimento."""
        if not detetados:
            return None
        ocupados = {b["drone"] for b in self.ambiente.barreiras_temporarias.values()}
        margens = {}
        intercecoes = {}
        voos = []
        for drone in self.drones.values():
            if drone.estado != "disponivel":
                continue
            movimento = self.movimentos.get(drone.id)
            percurso = self.percursos.get(drone.id, [])
            # Em trânsito, o primeiro nó do percurso já é o destino da aresta atual.
            caminho = percurso if movimento else [drone.posicao] + percurso
            voo = list(travessias_previstas(self.ambiente, caminho, drone.velocidade, movimento))
            if voo:
                voos.append(voo)
            plano = self.estrategia.planos.get(drone.id)
            if plano and plano["tipo"] == "intercetar":
                destino = plano["destino"]
                chegada = voo[-1][1] if voo else drone.posicao
                if chegada == destino:
                    tempo = voo[-1][3] if voo else 0
                    intercecoes[destino] = min(tempo, intercecoes.get(destino, math.inf))

            if (drone.id in self.movimentos or drone.id in ocupados
                    or self.tempo < drone.proxima_ativacao_barreira):
                continue
            margem = drone.energia_atual - self.consumo_barreira - self._energia_necessaria(drone, ativar=True)
            if margem >= 0:
                margens[drone] = margem

        if not margens:
            return None
        avaliacoes = self.estrategia.avaliar_barreiras(
            self.ambiente, detetados, self.duracao_barreira, self.movimentos, voos=voos)
        return self.estrategia.escolher_barreira(self.ambiente, avaliacoes, margens, intercecoes)

    def texto_proposta(self):
        p = self.proposta_barreira
        return (f"Proposta {p['drone']} · {p['origem']}-{p['destino']} · "
                f"{p['alvo']} +{p['beneficio']} passos")

    def passo(self, mostrar=False):
        # Um passo de simulação (ver a ordem no topo do ficheiro).
        self.alteracoes_do_passo.clear()
        # Também é possível iniciar a simulação chamando passo() diretamente.
        if self.tempo == 0:
            self._aplicar_eventos()
            self._registar_observacoes()
        self._resolver_intrusos()
        self._preparar_recargas()
        self._atualizar_perseguicao()
        self._iniciar_travessias()

        self.tempo += 1
        self._contar_passos_drones()
        self._aplicar_eventos()
        self.capturas_nas_arestas.clear()
        self._capturar_em_corredores()
        for ident in self._avancar_travessias():
            drone = self.drones.get(ident)
            if drone and drone.estado == "a_regressar" and not self.percursos[ident]:
                self._regressar(drone)
            elif (drone and self.estrategia is not None and drone.perfil == "sentinela"
                  and drone.estado == "disponivel" and drone.alvo is None
                  and drone.posicao == drone.posicao_inicial):
                drone.tarefa = f"vigia {drone.posicao}"
                self.registo.append((self.tempo, f"{ident} retomou a vigilância em {drone.posicao}"))
        self._resolver_intrusos()
        self._registar_observacoes()

        if mostrar:
            self.mostrar_estado()
            
    def _ficar_sem_energia(self, drone, motivo):
        self._cancelar_tarefa_drone(drone)
        drone.estacao_reservada = None
        drone.estado = "sem_energia"
        self.registo.append((self.tempo, f"{drone.id} ficou sem energia em {drone.posicao} ({motivo})"))
        
    
    def _contar_passos_drones(self):
        # Contabilidade de cada passo, por drone:
        #   - em movimento: +1 passo em movimento (a energia já foi gasta ao entrar na aresta);
        #   - parado: +1 passo parado e gasta consumo_parado.
        # Um drone que ainda nunca se mexeu está "em terra": não gasta nem custa nada.
        for drone in self.drones.values():
            if drone.estado == "sem_energia" or not drone.foi_ativado:
                continue
            if drone.estado == "a_carregar":
                drone.passos_parado += 1
                drone.energia_atual = min(drone.energia_max, drone.energia_atual + drone.taxa_recarga)
                if drone.energia_atual == drone.energia_max:
                    posto = drone.estacao_reservada
                    self.ambiente.libertar_estacao(posto, drone.id)
                    drone.estacao_reservada = None
                    drone.estado = "disponivel"
                    drone.tarefa = None
                    self.registo.append((self.tempo, f"{drone.id} terminou a recarga em {posto}"))
            elif drone.id in self.movimentos:
                drone.passos_movimento += 1
            else:
                drone.passos_parado += 1
                drone.gastar_energia(drone.consumo_parado)
                if drone.energia_atual == 0:
                    self._ficar_sem_energia(drone, "bateria esgotada")

           
    def _custos_drone(self, drone):
        return {
            "ativacao": drone.custo_ativacao if drone.foi_ativado else 0,
            "voo": drone.custo_voo * drone.passos_movimento,
            "parado": drone.custo_parado * drone.passos_parado,
            "recarga": drone.custo_recarga * drone.numero_recargas,
        }
        
         
    
    def ativar_barreira(self, id_drone, origem, destino, alvo=None):
        """Bloqueia novas travessias terrestres sem interromper as já iniciadas."""
        drone = self.drones[id_drone]
        ambiente = self.ambiente
        chave = frozenset((origem, destino))
        if chave not in ambiente.barreiras:
            raise ValueError("Não existe barreira nesta ligação.")
        if ambiente.barreira_ativa(chave) or not ambiente.portas.get(chave, True):
            raise ValueError("A ligação já está bloqueada.")
        if drone.estado != "disponivel" or id_drone in self.movimentos:
            raise ValueError("O drone tem de estar disponível num nó.")
        alvo = drone.alvo if alvo is None else alvo
        intruso = self.intrusos.get(alvo)
        if (not intruso or intruso.estado != "ativo" or intruso.tempo_entrada > self.tempo
                or intruso.primeira_detecao is None
                or (self.estrategia and alvo not in self.estrategia.conhecimento)):
            raise ValueError("O drone precisa de um alvo ativo já detetado.")
        bloqueios = ambiente.barreiras_temporarias
        if any(b["drone"] == id_drone for b in bloqueios.values()):
            raise ValueError("Este drone já controla uma barreira.")
        if self.tempo < drone.proxima_ativacao_barreira:
            raise ValueError(f"Próxima ativação possível em T {drone.proxima_ativacao_barreira}.")
        if drone.energia_atual < self.consumo_barreira:
            raise ValueError("Bateria insuficiente para ativar a barreira.")
        visiveis = saltos_ate(ambiente.mapa_voo(), drone.posicao, drone.alcance_deteccao)
        if chave.isdisjoint(visiveis):
            raise ValueError("A barreira está fora do alcance do drone.")

        fim = self.tempo + self.duracao_barreira
        bloqueios[chave] = {"drone": id_drone, "alvo": alvo, "fim": fim}
        if self._locais_sem_saida():
            del bloqueios[chave]
            raise ValueError("A barreira deixaria locais sem rota de evacuação.")

        drone.gastar_energia(self.consumo_barreira)
        drone.foi_ativado = True
        drone.proxima_ativacao_barreira = self.tempo + self.intervalo_barreira
        msg = f"{id_drone} ativou barreira {origem}-{destino} até T {fim} (alvo {alvo})"
        self.registo.append((self.tempo, msg))
        self.alteracoes_do_passo.append((False, msg))
        if drone.energia_atual == 0:
            self._ficar_sem_energia(drone, "ativação de barreira")

    def desativar_barreira(self, id_drone, origem, destino):
        chave = frozenset((origem, destino))
        bloqueio = self.ambiente.barreiras_temporarias.get(chave)
        if not bloqueio or bloqueio["drone"] != id_drone:
            raise ValueError("Só o drone que ativou a barreira pode libertá-la.")
        self._libertar_barreira(chave, "decisão do drone")

    def _libertar_barreira(self, chave, motivo):
        bloqueio = self.ambiente.barreiras_temporarias.pop(chave)
        u, v = sorted(chave)
        livre = v in self.ambiente.vizinhos(u)
        msg = f"{bloqueio['drone']} libertou barreira {u}-{v} ({motivo})"
        if not livre:
            msg += " · ligação bloqueada pelo edifício"
        self.registo.append((self.tempo, msg))
        self.alteracoes_do_passo.append((livre, msg))

    def _locais_sem_saida(self):
        # Conjunto dos nós que NÃO têm caminho (com as ligações abertas agora) até uma saída
        return {no for no in self.ambiente.grafo if not self.ambiente.existe_rota_saida(no)}

    def _preservar_evacuacao(self, sem_saida_antes):
        """Dá prioridade ao edifício se bastar libertar bloqueios dos drones."""
        if not self._locais_sem_saida() - sem_saida_antes:
            return True
        bloqueios = self.ambiente.barreiras_temporarias
        if not bloqueios:
            return False

        # Testar primeiro sem bloqueios, sem perder nenhum se o evento for inválido.
        self.ambiente.barreiras_temporarias = {}
        if self._locais_sem_saida() - sem_saida_antes:
            self.ambiente.barreiras_temporarias = bloqueios
            return False
        for chave, bloqueio in bloqueios.items():
            self.ambiente.barreiras_temporarias[chave] = bloqueio
            if self._locais_sem_saida() - sem_saida_antes:
                self._libertar_barreira(chave, "rota de evacuação")
        return True

    def _evento_recarga(self, evento):
        posto = evento.get("estacao")
        disponivel = evento.get("disponivel")
        if not isinstance(posto, str) or posto not in self.ambiente.estacoes:
            raise ValueError(f"Estação de recarga desconhecida: {posto}")
        if not isinstance(disponivel, bool):
            raise ValueError(f"Evento de {posto}: 'disponivel' deve ser true ou false")

        estacao = self.ambiente.estacoes[posto]
        if estacao["disponivel"] == disponivel:
            self.registo.append((self.tempo, f"Estação {posto}: evento sem efeito (já estava assim)"))
            return

        estacao["disponivel"] = disponivel
        estado = "voltou a estar disponível" if disponivel else "ficou indisponível"
        mensagem = f"Estação {posto} {estado}"
        self.registo.append((self.tempo, mensagem))
        self.alteracoes_do_passo.append((disponivel, mensagem))

    def _cancelar_reserva(self, drone):
        posto = drone.estacao_reservada
        if drone.estado == "a_carregar":
            self.ambiente.libertar_estacao(posto, drone.id)
            motivo = f"interrompeu a recarga em {posto}"
        else:
            motivo = f"cancelou a reserva de {posto}"
        self.registo.append((self.tempo, f"{drone.id} {motivo}"))
        drone.estacao_reservada = None
        drone.estado = "a_regressar"
        drone.tarefa = "procurar outra estação"
        # A travessia já foi paga. O destino mantém-se até à chegada.
        movimento = self.movimentos.get(drone.id)
        self.percursos[drone.id] = [movimento["destino"]] if movimento else []

    def _aplicar_eventos(self):
        for chave, bloqueio in list(self.ambiente.barreiras_temporarias.items()):
            if self.tempo >= bloqueio["fim"]:
                self._libertar_barreira(chave, "prazo terminado")
        # Aplica os eventos agendados para este instante (ou já atrasados).
        while self.eventos and self.eventos[0]["tempo"] <= self.tempo:
            evento = self.eventos.pop(0)
            tipo = evento["tipo"]
            if tipo == "recarga":
                self._evento_recarga(evento)
                continue
            if tipo != "porta":
                raise ValueError(f"Tipo de evento desconhecido: {tipo}")
            ligacao = f"{evento['origem']}-{evento['destino']}"
            chave = frozenset((evento["origem"], evento["destino"]))

            novo = evento["aberta"]
            antigo = self.ambiente.portas.get(chave)

            if antigo == novo:
                self.registo.append((self.tempo, f"{tipo} {ligacao}: evento sem efeito (já estava assim)"))
                continue

            sem_saida_antes = self._locais_sem_saida()
            self.ambiente.alterar_porta(evento["origem"], evento["destino"], novo)

            # Garantia do enunciado: o evento não pode deixar locais sem rota de evacuação
            if not self._preservar_evacuacao(sem_saida_antes):
                self.ambiente.alterar_porta(evento["origem"], evento["destino"], antigo)   # desfazer
                self.registo.append((self.tempo, f"{tipo} {ligacao}: evento recusado "
                                                 f"(deixaria locais sem rota de evacuação)"))
                continue

            texto = "abriu" if novo else "fechou"
            livre = novo and not self.ambiente.barreira_ativa(chave)
            self.registo.append((self.tempo, f"{tipo} {ligacao} {texto}"))
            self.alteracoes_do_passo.append((livre, f"{tipo.capitalize()} {ligacao} {texto}"))

        # Decidir com todas as alterações deste instante já aplicadas.
        for drone in self.drones.values():
            posto = drone.estacao_reservada
            if posto and not self.ambiente.estacoes[posto]["disponivel"]:
                self._cancelar_reserva(drone)
                if drone.id not in self.movimentos:
                    self._regressar(drone)

            
    def _largar_bens(self, intruso):
        # Em trânsito, posicao ainda é o último nó ocupado pelo intruso.
        for ident in intruso.bens_recolhidos:
            bem = self.ambiente.bens[ident]
            bem["local"] = intruso.posicao
            bem["disponivel"] = True
            intruso.bens_largados.append(ident)
            self.registo.append((self.tempo, f"{intruso.id} largou {ident} em {intruso.posicao}"))
        intruso.bens_recolhidos.clear()

    def _encontro_no_corredor(self, drone, intruso):
        voo = self.movimentos.get(drone.id)
        if voo is None:
            return False
        fuga = self.movimentos[intruso.id]
        u, v = fuga["origem"], fuga["destino"]
        if (voo["origem"], voo["destino"]) == (v, u):
            return True
        if (voo["origem"], voo["destino"]) != (u, v):
            return False

        rd, ri = voo["tempo_restante"], fuga["tempo_restante"]
        if rd == ri == 1:
            return False  # Chegada simultânea: a captura é resolvida no nó.
        comprimento = self.ambiente.grafo[u][v]
        td = custo_aresta(comprimento, drone.velocidade)
        ti = custo_aresta(comprimento, intruso.velocidade)
        # A fração por percorrer é restante / duração. Comparamos sem arredondar.
        atras = rd * ti > ri * td
        alcanca = (rd - 1) * ti <= (ri - 1) * td
        return atras and alcanca

    def _capturar_em_corredores(self):
        for id_intruso, intruso in self.intrusos.items():
            mov_intruso = self.movimentos.get(id_intruso)
            if intruso.estado != "ativo" or mov_intruso is None:
                continue # so interessam intrusos ativos 
            
            for id_drone, drone in self.drones.items():
                if self._encontro_no_corredor(drone, intruso):
                    intruso.estado = "capturado"
                    intruso.tempo_resolucao = self.tempo
                    intruso.capturado_por = id_drone
                    if self.estrategia is not None:
                        self.estrategia.esquecer_alvo(id_intruso)
                    self.capturas_nas_arestas[id_intruso] = frozenset(
                        (mov_intruso["origem"], mov_intruso["destino"])
                    )
                    #o intruso para, ou seja, cancela a travessia e o resto do percurso
                    del self.movimentos[id_intruso]
                    self.percursos.pop(id_intruso, None)
                    self.bloqueados.discard(id_intruso)
                    self.registo.append((
                        self.tempo,
                        f"{id_intruso} capturado por {id_drone} no corredor "
                        f"{mov_intruso['origem']}--{mov_intruso['destino']}"
                    ))
                    self._largar_bens(intruso)
                    break
    
    
    def _locais_bens_disponiveis(self):
        #nos onde ainda ha um bem por recolher
        return {bem["local"] for bem in self.ambiente.bens.values() if bem["disponivel"]}
    
    
    def _drones_visiveis(self, intruso):
        # Só o que é visível agora influencia a fuga. A memória permite
        # reconhecer um drone já detetado enquanto atravessa uma aresta.
        if intruso.id in self.movimentos:
            return {}
        visiveis = saltos_ate(self.ambiente, intruso.posicao, intruso.alcance_deteccao)
        conhecidos = intruso.drones_conhecidos
        vistos = {}
        for drone in self.drones.values():
            if drone.estado == "sem_energia":
                conhecidos.pop(drone.id, None)
                continue
            posicao = posicao_observada(self.ambiente, drone, visiveis, self.movimentos, conhecidos)
            if posicao is not None:
                conhecidos[drone.id] = posicao
                vistos[posicao] = visiveis[posicao]
            elif conhecidos.get(drone.id) == intruso.posicao:
                conhecidos.pop(drone.id, None)
        return vistos

    def _caminho_seguro(self, intruso, objetivos):
        # A* que evita os drones vistos e os nós à volta deles; se assim não houver
        # caminho, calcula o caminho normal (mais vale arriscar do que ficar preso).
        perigo = set()
        for posicao in self._drones_visiveis(intruso):
            perigo.add(posicao)
            perigo.update(self.ambiente.vizinhos(posicao))
        perigo.discard(intruso.posicao)

        if perigo:
            vista = AmbienteSemZonas(self.ambiente, perigo)
            resultado = a_estrela(vista, intruso.posicao, objetivos, intruso.velocidade)
            if resultado["sucesso"]:
                return resultado
        return a_estrela(self.ambiente, intruso.posicao, objetivos, intruso.velocidade)


    def _caminho_recolhedor(self, intruso, locais):
        # Recolhedor: o bem com melhor valor por passo de caminho (valor / custo)
        melhor, melhor_razao = None, -1
        for local in sorted(locais):                      # sorted -> desempate por nome
            r = a_estrela(self.ambiente, intruso.posicao, local, intruso.velocidade)
            if not r["sucesso"]:
                continue
            valor = sum(b["valor"] for b in self.ambiente.bens.values()
                        if b["disponivel"] and b["local"] == local)
            razao = valor / max(r["custo"], 1)
            if razao > melhor_razao:
                melhor, melhor_razao = r, razao
        return melhor


    def _escolher_bem(self, intruso):
        """Devolve o ID escolhido e o percurso até ao bem, sem fixar já a saída."""
        melhor_chave = None
        escolha = (None, None)
        for id_bem, bem in self.ambiente.bens.items():
            if not bem["disponivel"]:
                continue
            local = bem["local"]
            ida = a_estrela(self.ambiente, intruso.posicao, local, intruso.velocidade)
            if not ida["sucesso"]:
                continue

            if intruso.perfil == "ganancioso":
                prioridade = -bem["valor"]  # o maior valor fica em primeiro
            else:
                fuga = a_estrela(self.ambiente, local, self.ambiente.saidas, intruso.velocidade)
                if not fuga["sucesso"]:
                    continue
                prioridade = ida["custo"] + fuga["custo"]

            # Em empate, prefere chegar mais cedo ao bem.
            chave = (prioridade, ida["custo"], local, id_bem)
            if melhor_chave is None or chave < melhor_chave:
                melhor_chave = chave
                escolha = (id_bem, ida)
        return escolha

    def _planear_intruso(self, id_intruso):
        # Escolhe o próximo destino de um intruso parado num nó, conforme o perfil:
        #   - ainda quer bens (menos do que max_bens e não desistiu) e há bens -> um bem
        #   - caso contrário -> a saída mais próxima
        # O cauteloso (evita_drones) calcula caminhos que contornam os drones que vê.
        intruso = self.intrusos[id_intruso]
        resultado = None

        quer_bens = (len(intruso.bens_recolhidos) < intruso.max_bens
                     and not intruso.a_fugir)
        intruso.bem_alvo = None
        if quer_bens and intruso.perfil in ("ganancioso", "apressado"):
            intruso.bem_alvo, resultado = self._escolher_bem(intruso)
        elif quer_bens:
            locais = self._locais_bens_disponiveis()
            if locais:
                if intruso.evita_drones:
                    resultado = self._caminho_seguro(intruso, locais)   # o mais perto, com segurança
                else:
                    resultado = self._caminho_recolhedor(intruso, locais)

        objetivo = "bem"
        if resultado is None or not resultado["sucesso"]:
            if intruso.evita_drones:
                resultado = self._caminho_seguro(intruso, self.ambiente.saidas)
            else:
                resultado = a_estrela(self.ambiente, intruso.posicao,
                                      self.ambiente.saidas, intruso.velocidade)
            objetivo = "saida"

        if resultado["sucesso"]:
            intruso.objetivo = objetivo
            self.atribuir_percurso(id_intruso, resultado["caminho"])
        elif intruso.perfil in ("ganancioso", "apressado"):
            intruso.objetivo = None
            self.percursos[id_intruso] = []
                
                    

    
    def _resolver_intrusos(self):
        drones_por_posicao = {}
        
        for id_drone, drone in self.drones.items():
            if id_drone not in self.movimentos and drone.estado != "sem_energia":
                drones_por_posicao.setdefault(drone.posicao, id_drone)#guarda o primeiro drone de cada posicao

        for id_intruso, intruso in self.intrusos.items():
            if (intruso.estado != "ativo"
                or id_intruso in self.movimentos
                or intruso.tempo_entrada > self.tempo):
                continue

            if intruso.posicao in drones_por_posicao:
                intruso.estado = "capturado"
                intruso.capturado_por = drones_por_posicao[intruso.posicao]
                self.registo.append((self.tempo, f"{id_intruso} capturado em {intruso.posicao}"))
                self._largar_bens(intruso)
            elif self.exercicio_procura:
                continue  # O alvo fica imóvel até ser capturado.
            elif intruso.posicao in self.ambiente.saidas and intruso.objetivo == "saida":
                intruso.estado = "fugido"
                self.registo.append((self.tempo, f"{id_intruso} fugiu por {intruso.posicao}"))
            else:
                # Escolher antes de recolher, mesmo quando o intruso começa sobre um bem.
                seletivo = intruso.perfil in ("ganancioso", "apressado")
                if seletivo and (intruso.objetivo is None or
                                 (intruso.bem_alvo is not None and
                                  not self.ambiente.bens[intruso.bem_alvo]["disponivel"])):
                    self._planear_intruso(id_intruso)
                    if intruso.objetivo is None:
                        continue

                # Os restantes perfis aproveitam também os bens de passagem.
                if len(intruso.bens_recolhidos) < intruso.max_bens:
                    for id_bem, bem in self.ambiente.bens.items():
                        if seletivo and id_bem != intruso.bem_alvo:
                            continue
                        if (bem["local"] == intruso.posicao
                                and bem["disponivel"] 
                                and self.ambiente.recolher_bem(id_bem, intruso.posicao)):
                            intruso.bens_recolhidos.append(id_bem)
                            intruso.tempo_recolha = self.tempo # marca o tempo em que o bem foi recolhido
                            # Na fuga, recolher de passagem não altera a rota para a saída.
                            if not intruso.a_fugir:
                                self.percursos[id_intruso] = []
                            self.registo.append((self.tempo, f"{id_intruso} recolheu o bem {id_bem} em {intruso.posicao}"))
                            break

                
                #decidir se o intruso precisa de um novo destino
                precisa_de_plano = not self.percursos.get(id_intruso)
                
                if intruso.objetivo == "bem" and self.percursos.get(id_intruso):
                    destino = self.percursos[id_intruso][-1] # e o ultimo no do percurso, ou seja, o destino final
                    if destino not in self._locais_bens_disponiveis():
                        precisa_de_plano = True
                        self.registo.append((self.tempo,
                                             f"{id_intruso} muda de destino: já nao ha bem em {destino}"))
                if id_intruso in self.bloqueados:
                    precisa_de_plano = True
                    self.bloqueados.discard(id_intruso)
                    self.registo.append((self.tempo, f"{id_intruso} replaneia: caminho bloqueado em {intruso.posicao}"))  
                
                    
                # Cauteloso: reage aos drones que vê
                if intruso.evita_drones:
                    vistos = self._drones_visiveis(intruso)
                    # drone a 1 corredor e ainda sem bem -> desiste e foge
                    if (not intruso.bens_recolhidos and not intruso.a_fugir
                            and any(d <= 1 for d in vistos.values())):
                        intruso.a_fugir = True
                        precisa_de_plano = True
                        self.registo.append((self.tempo,
                            f"{id_intruso} vê um drone muito perto: desiste de procurar bens e foge"))
                    # drones diferentes dos da última decisão -> replaneia para os contornar
                    elif vistos and frozenset(vistos) != intruso.drones_vistos:
                        precisa_de_plano = True
                        self.registo.append((self.tempo,
                            f"{id_intruso} vê drones em {sorted(vistos)}: replaneia"))
                    intruso.drones_vistos = frozenset(vistos) 
                    
                      
                if precisa_de_plano:
                    self._planear_intruso(id_intruso)
                continue

            intruso.tempo_resolucao = self.tempo # marca o tempo em que o intruso foi resolvido (capturado ou fugido)
            if self.estrategia is not None:
                self.estrategia.esquecer_alvo(id_intruso)

            self.percursos.pop(id_intruso, None)
            self.bloqueados.discard(id_intruso)

        for chave, bloqueio in list(self.ambiente.barreiras_temporarias.items()):
            alvo = self.intrusos[bloqueio["alvo"]]
            if alvo.estado != "ativo":
                self._libertar_barreira(chave, f"{alvo.id} {alvo.estado}")

        self._limpar_alvos_invalidos()


    def tem_percursos_pendentes(self):
        # True se algum agente ainda está a atravessar uma aresta ou tem nós por visitar
        return (bool(self.movimentos) or any(self.percursos.values())
                or any(d.estado == "a_carregar" for d in self.drones.values()))
    
    def resultados(self):
    # Resumo da missão (métricas decididas na Fase 1).
    # Devolve um dicionário: o main.py mostra-o e, na Fase 5, as
    # experiências vão guardá-lo como uma linha de CSV.
        valor_bem = {id_bem: bem["valor"] for id_bem, bem in self.ambiente.bens.items()}

        por_intruso = {}
        for id_intruso, intruso in self.intrusos.items():
            if intruso.tempo_entrada > self.tempo:
                continue   # ainda não tinha entrado: não conta
            if intruso.estado == "ativo":
                estado = "nao_resolvido"   # o tempo acabou antes de ser capturado ou fugir
            else:
                estado = intruso.estado
            tempo_ate_resolver = None
            if intruso.tempo_resolucao is not None:
                tempo_ate_resolver = intruso.tempo_resolucao - intruso.tempo_entrada
            tempo_ate_detecao = None
            if intruso.primeira_detecao is not None:
                tempo_ate_detecao = intruso.primeira_detecao - intruso.tempo_entrada
            # Nos resultados individuais interessa a carga no instante da resolução.
            carga = intruso.bens_largados or intruso.bens_recolhidos
            por_intruso[id_intruso] = {
                "estado": estado,
                "tempo_ate_resolver": tempo_ate_resolver,
                "tempo_ate_detecao": tempo_ate_detecao,
                "capturado_por": intruso.capturado_por,
                "bens": list(carga),
                "valor_bens": sum(valor_bem[b] for b in carga),
            }
            
        por_drone = {}
        for id_drone, drone in self.drones.items():
            custos = self._custos_drone(drone)
            por_drone[id_drone] = {
                "estado": drone.estado,
                "energia_consumida": drone.energia_consumida,
                "energia_final": drone.energia_atual,
                "energia_max": drone.energia_max,
                "passos_movimento": drone.passos_movimento,
                "passos_parado": drone.passos_parado,
                "recargas": drone.numero_recargas,
                "custos": custos,
                "custo": sum(custos.values()),
            }
        custo_total = sum(d["custo"] for d in por_drone.values())
            
        capturados = [d for d in por_intruso.values() if d["estado"] == "capturado"]
        fugidos = [d for d in por_intruso.values() if d["estado"] == "fugido"]
        nao_resolvidos = [d for d in por_intruso.values() if d["estado"] == "nao_resolvido"]
        total = len(por_intruso)
        # O mesmo bem pode mudar de mãos. Só o seu estado atual conta no total.
        largados = {b for d in capturados for b in d["bens"]}
        transportados = {b for d in fugidos + nao_resolvidos for b in d["bens"]}
        recuperados = largados - transportados
        total_bens = len(self.ambiente.bens)
        bens_perdidos = sum(len(d["bens"]) for d in fugidos)
        bens_em_posse = sum(len(d["bens"]) for d in nao_resolvidos)
        protegidos = total_bens - bens_perdidos - bens_em_posse
        if not self.terminou():
            resultado = "em curso"
        elif total_bens and protegidos == 0:
            resultado = "falhanço"
        elif protegidos < total_bens:
            resultado = "falhanço parcial"
        elif total > 0 and len(capturados) == total:
            resultado = "sucesso total"
        else:
            resultado = "sucesso parcial"
        tempos_captura = [d["tempo_ate_resolver"] for d in capturados]
        tempos_detecao = [d["tempo_ate_detecao"] for d in por_intruso.values()
                          if d["tempo_ate_detecao"] is not None]
        return {
            "resultado": resultado,
            "duracao": self.tempo,
            "total_intrusos": total,
            "capturados": len(capturados),
            "fugidos": len(fugidos),
            "nao_resolvidos": len(nao_resolvidos),
            "taxa_captura": len(capturados) / total if total else None,
            "tempo_captura_medio": (sum(tempos_captura) / len(tempos_captura)
                                    if tempos_captura else None),
            "tempo_detecao_medio": (sum(tempos_detecao) / len(tempos_detecao)
                                    if tempos_detecao else None),
            "total_bens": total_bens,
            "bens_protegidos": protegidos,
            "bens_perdidos": bens_perdidos,
            "bens_em_posse": bens_em_posse,
            "valor_perdido": sum(d["valor_bens"] for d in fugidos),
            "valor_recuperado": sum(valor_bem[b] for b in recuperados),
            "valor_em_posse": sum(d["valor_bens"] for d in nao_resolvidos),
            "valor_nunca_recolhido": sum(valor_bem[b] for b in valor_bem.keys() - largados - transportados),
            "intrusos": por_intruso,
            
            
            # Drones: custos, utilização e energia (Fase 1)
            "custo_total": custo_total,
            "custo_por_captura": (custo_total / len(capturados)) if capturados else None,
            "drones_usados": sum(1 for d in self.drones.values() if d.foi_ativado),
            "total_drones": len(self.drones),
            "falhas_energia": sum(1 for d in self.drones.values() if d.estado == "sem_energia"),
            "recargas": sum(d.numero_recargas for d in self.drones.values()),
            "pesquisas": getattr(self.estrategia, "n_pesquisas", 0),
            "nos_explorados": getattr(self.estrategia, "nos_explorados", 0),
            "tempo_pesquisa_ms": 1000 * getattr(self.estrategia, "tempo_pesquisa", 0.0),
            "replaneamentos_intrusos": sum("replaneia" in t for _, t in self.registo),
            "drones": por_drone,
        }

    def executar(self, mostrar=False, max_passos=None, ate_percursos_acabarem=False):
        # Corre até terminou() e devolve o tempo final. Paragens opcionais:
        #   max_passos              -> no máximo N passos;
        #   ate_percursos_acabarem  -> pára quando já ninguém tem percurso por cumprir
        #                              (útil em demonstrações, enquanto não há captura/fuga).
        self._aplicar_eventos()  # Eventos marcados para o instante 0
        self._resolver_intrusos()
        self._registar_observacoes()
        if self.exercicio_procura and not self.terminou():
            self._atualizar_perseguicao()
        if mostrar:
            self.mostrar_estado()
        passos = 0
        while not self.terminou():
            if max_passos is not None and passos >= max_passos:
                break
            if ate_percursos_acabarem and not self.tem_percursos_pendentes():
                break

            if mostrar:
                input("Pressione Enter para avançar para o próximo tempo...")
            
            self.passo(mostrar=mostrar)
            passos += 1
        return self.tempo

    # ------------------------------------------------------------------
    # Visualização
    # ------------------------------------------------------------------
    def _e_grelha(self):
        # imprimir_mapa só sabe desenhar nós do tipo letra+número (A1, B3, ...)
        return all(re.fullmatch(r"[A-Z]\d+", no) for no in self.ambiente.grafo)

    def mostrar_estado(self):
        print(f"\n===== Tempo: {self.tempo} =====\n")

        for id_agente, mov in self.movimentos.items():
            print(f"{id_agente} em movimento: {mov['origem']} -> {mov['destino']} "
                  f"faltam: {mov['tempo_restante']} passo(s)")
        print()

        if self.proposta_barreira:
            print(f"T{self.proposta_barreira['tempo']} · {self.texto_proposta()}")
        if self.alteracoes_do_passo:
            print("Eventos do ambiente")
            for livre, mensagem in self.alteracoes_do_passo:
                cor = VERDE_FORTE if livre else VERMELHO_FORTE
                print(f"  {cor}● {mensagem}{RESET}")
            print()

        # Os agentes em trânsito são desenhados nas arestas.
        pos_drones = {}
        for id_drone, drone in self.drones.items():
            if id_drone not in self.movimentos:
                pos_drones.setdefault(drone.posicao, []).append(id_drone) # lista de drones no mesmo nó

        pos_intrusos = {}
        for id_intruso, intruso in self.intrusos.items():
            if id_intruso in self.capturas_nas_arestas:
                continue  # A captura é desenhada no corredor, nunca no nó de origem.
            resolvido_agora = ( # server para poder mostrar intrusos que acabaram de ser resolvidos (capturados/fugidos) no mesmo passo
                getattr(intruso, "tempo_resolucao", None) == self.tempo
            )
            if (intruso.tempo_entrada <= self.tempo
                    and (intruso.estado == "ativo" or resolvido_agora)
                    and id_intruso not in self.movimentos):
                pos_intrusos.setdefault(intruso.posicao, []).append(id_intruso) # lista de intrusos no mesmo nó
        bens = {b["local"] for b in self.ambiente.bens.values() if b["disponivel"]}
        recargas = {e["local"] for e in self.ambiente.estacoes.values()}

        nos_a_carregar = set()

        for estacao in self.ambiente.estacoes.values():
            id_drone = estacao["drone_a_carregar"]

            if (estacao["disponivel"] 
                and id_drone in self.drones
                and id_drone not in self.movimentos
                and self.drones[id_drone].posicao == estacao["local"]):
                nos_a_carregar.add(estacao["local"])


        nos_com_recolha = { #Conjunto de nós onde intrusos recolheram bens neste passo
            intruso.posicao
            for id_intruso, intruso in self .intrusos.items()
            if getattr(intruso, "tempo_recolha", None) ==self.tempo
            and id_intruso not in self.movimentos
        }

        intrusos_com_bens = {
            id_intruso for id_intruso, intruso in self.intrusos.items()
            if intruso.estado == "ativo" and intruso.bens_recolhidos
        }

        drones_sem_energia = {
            id_drone for id_drone, drone in self.drones.items()
            if drone.estado == "sem_energia"
        }
        if self._e_grelha():
            imprimir_mapa(self.ambiente, pos_drones, pos_intrusos, bens,
                          self.ambiente.saidas, recargas, self.movimentos, 
                          nos_a_carregar, nos_com_recolha, intrusos_com_bens, drones_sem_energia,
                          arestas_com_captura=set(self.capturas_nas_arestas.values()))
            self.mostrar_legenda()
        else:
            print("Drones:  ", {i: d.posicao for i, d in self.drones.items()})
            print("Intrusos:", {k: i.posicao for k, i in self.intrusos.items()
                                if i.tempo_entrada <= self.tempo})

        print("\nAlvos dos drones")
        for id_drone, drone in sorted(self.drones.items()):
            alvo = drone.tarefa if drone.tarefa is not None else "Sem alvo"
            cor = VERDE_ESCURO if id_drone in drones_sem_energia else AZUL
            bateria = f"({drone.energia_atual:g}/{drone.energia_max:g})"
            print(f"  {cor}{id_drone}{RESET} {AZUL_CLARO}{bateria:<11}{RESET} → {alvo}")

        print("\nPerfis e objetivos dos intrusos")
        for ident, intruso in self.intrusos.items():
            if intruso.tempo_entrada > self.tempo:
                continue
            percurso = self.percursos.get(ident)
            if intruso.estado != "ativo":
                if intruso.tempo_resolucao != self.tempo:
                    continue
                objetivo = "Capturado" if intruso.estado == "capturado" else "Fugiu"
            elif self.exercicio_procura:
                objetivo = "Alvo imóvel"
            elif percurso and intruso.objetivo == "bem":
                objetivo = f"Recolher bem em {percurso[-1]}"
            elif percurso and intruso.objetivo == "saida":
                objetivo = f"Fugir por {percurso[-1]}"
            else:
                objetivo = "Sem rota definida"
            cor = LARANJA if ident in intrusos_com_bens else VERMELHO
            print(f"  {cor}{ident}{RESET} {intruso.perfil.capitalize():<11} → {objetivo}")


    @staticmethod
    def mostrar_legenda():
        print(f"{AZUL}DR{RESET} - Drone   {VERMELHO}IN{RESET} - Intruso   "
              f"{LARANJA}IN{RESET} - Intruso com bem, a fugir   "
              f"{AMARELO}B{RESET} - Bem   {VERDE}S{RESET} - Saída   "
              f"{AZUL_CLARO}R{RESET} - Recarga   {VERMELHO}R{RESET} - Indisponível")
        print(f"{FUNDO_VERDE}{BRANCO}CAPT{RESET} - Intruso capturado   "
              f"{FUNDO_VERMELHO}{BRANCO}FUGA{RESET} - Intruso fugido   "
              f"{FUNDO_DOURADO}{BRANCO} I {RESET} - Intruso recolheu um bem   "
              f"{AZUL_CLARO}D{RESET} - Drone a carregar   "
              f"{VERDE_ESCURO}DR{RESET} - Drone sem energia")
        print(f"{CINZENTO}─3─{RESET} - Ligação e comprimento   "
              f"{VERDE}─3─{RESET} - Porta aberta   "
              f"{VERMELHO}X3{RESET} - Porta fechada   "
              f"{AMARELO}─3─ / X3{RESET} - Barreira inativa / ativa (drones sobrevoam)")
