# MOTOR DE SIMULAÇÃO
# Executa uma missão por passos de tempo discretos.
#
# ORDEM DE UM PASSO (regra temporal da Fase 1: sem isto o resultado dependeria
# da ordem em que o código está escrito). Em cada chamada a passo():
#   1. o tempo avança uma unidade;
#   2. [Fase 3, pontos seguintes] eventos do mapa (portas/barreiras) -> deteção/captura/fuga
#   3. as travessias em curso avançam; quem chega ao destino atualiza a posição
#      (agentes processados por ORDEM DE ID — desempate da Fase 1);
#   4. quem ficou num nó com percurso por cumprir começa a travessia seguinte;
#   5. [Fase 3, pontos seguintes] recolha de bens, energia e recarga.
# Só os passos 1, 3 e 4 estão implementados nesta versão (ciclo + movimento).

import json
import re

from ambiente import Ambiente
from agentes import Drone, Intruso
from procura import custo_aresta, a_estrela
from coordenacao import PerseguicaoDireta, saltos_ate
import json
import random
import re


# Cores
AZUL = "\033[34m"
VERMELHO = "\033[31m"
LARANJA = "\033[38;2;255;140;0m"
AMARELO = "\033[33m"
VERDE = "\033[32m"
ROXO = "\033[35m"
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
                  intrusos_com_bens=()):
    # Neste momento apenas suporta o cenário 02_dinamico

    def destacar(no, texto, cor_normal=""):
        fundo = ""
        if no in drones and no in intrusos:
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
        elif no in drones:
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

                        if chave in agentes_nas_arestas:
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
                            if ambiente.barreiras[chave]:
                                print(f"{AMARELO} X{comprimento}  {RESET}", end="")
                            else:
                                print(f"{AMARELO} ─{comprimento}─ {RESET}", end="")
                        elif j in ambiente.grafo[anterior]:
                            comprimento = ambiente.grafo[anterior][j] # Comprimento da aresta entre os nós
                            print(f"{CINZENTO} ─{comprimento}─ {RESET}", end="")
                        else:
                            print("     ", end="")

                    # Imprimir intervenientes no nó ou simplesmente o nó vazio
                    if j in drones and j in intrusos:
                        etiqueta, cor = "CAPT", BRANCO
                    elif j in intrusos and j in saidas:
                        etiqueta, cor = "FUGA", BRANCO
                    elif j in intrusos and j in nos_com_recolha:
                        etiqueta, cor = "RECL", AMARELO
                    elif j in drones:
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
                        etiqueta, cor = "R", AZUL_CLARO
                    else:
                        etiqueta, cor = "", ""

                    print(destacar(j, f"|{etiqueta:^4}|", cor), end="")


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

                        if chave in agentes_nas_arestas:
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
                            if ambiente.barreiras[chave]:
                                print(f"   {AMARELO} X {comprimento}{RESET}", end="")
                            else:
                                print(f"   {AMARELO}|{comprimento}{RESET}", end="")

                        elif no_baixo in ambiente.grafo[j]:
                            comprimento = ambiente.grafo[j][no_baixo] # Comprimento da aresta entre os nós
                            print(f"   {CINZENTO}│{comprimento}{RESET}", end="")
                        else:
                            print("   ", end="")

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
    def __init__(self, ambiente, drones, intrusos, duracao_maxima=100, perseguicao=True, eventos=(), estrategia=None):
        self.ambiente = ambiente

        # Dicionários id -> objeto, guardados por ordem de id (desempate da Fase 1)
        self.drones = {d.id: d for d in sorted(drones, key=lambda d: d.id)}
        self.intrusos = {i.id: i for i in sorted(intrusos, key=lambda i: i.id)}

        repetidos = set(self.drones) & set(self.intrusos)
        if repetidos:
            raise ValueError(f"Identificadores repetidos: {sorted(repetidos)}")

        self.duracao_maxima = duracao_maxima
        self.tempo = 0

        # Estado do movimento de cada agente (drone OU intruso), indexado por id:
        #   movimentos[id] = {"origem", "destino", "tempo_restante"}  -> está a atravessar uma aresta
        #   percursos[id]  = [nó, nó, ...]                            -> nós que faltam visitar
        self.movimentos = {}
        self.percursos = {}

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
        
        # Eventos do edifício ainda por aplicar (portas/barreiras), por ordem de tempo
        self.eventos = sorted(eventos, key=lambda e: e["tempo"])

    # ------------------------------------------------------------------
    # Construção a partir de um cenário JSON
    # ------------------------------------------------------------------
    @classmethod
    def carregar(cls, caminho, estrategia=None, semente=None):
        # semente=None: o cenário tal como está no JSON (comportamento de sempre).
        # semente=N:    cada intruso entra por um ponto e num instante sorteados
        #               (mesma semente -> mesma situação; ver _sortear_entradas).
        ambiente = Ambiente.carregar_json(caminho)

        with open(caminho, encoding="utf-8") as ficheiro:
            dados = json.load(ficheiro)

        if semente is not None:
            cls._sortear_entradas(ambiente, dados, semente)

        drones = [
            Drone(
                id=d["id"], posicao=d["posicao"], velocidade=d["velocidade"],
                energia_atual=d["energia_atual"], energia_max=d["energia_max"],
                consumo_movimento=d["consumo_movimento"], consumo_parado=d["consumo_parado"],
                taxa_recarga=d["taxa_recarga"], custo_ativacao=d["custo_ativacao"],
                custo_voo=d["custo_voo"], custo_parado=d["custo_parado"],
                custo_recarga=d["custo_recarga"],
                alcance_deteccao=d.get("alcance_deteccao", 2),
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
        return cls(ambiente, drones, intrusos, duracao, eventos= eventos, estrategia=estrategia)
    
    
    @staticmethod
    def _sortear_entradas(ambiente, dados, semente, distancia_minima=3, atraso_maximo=5):
        # Repetições das experiências: a semente decide ONDE e QUANDO cada intruso entra.
        #   - pontos de entrada: a lista "entradas" do cenário, se existir; senão, os nós
        #     sem drone e sem bem a pelo menos 'distancia_minima' saltos de todos os drones;
        #   - instante: o do cenário mais um atraso sorteado entre 0 e 'atraso_maximo'.
        # O mapa, os drones, os bens e os eventos ficam iguais.
        rng = random.Random(semente)     # gerador próprio: não depende de mais nada

        entradas = dados.get("entradas")
        if not entradas:
            perto_de_drones = set()
            for d in dados["drones"]:
                perto_de_drones.update(saltos_ate(ambiente, d["posicao"], distancia_minima - 1))
            locais_bens = {b["local"] for b in dados["bens"]}
            entradas = [no for no in ambiente.grafo
                        if no not in perto_de_drones and no not in locais_bens]
        entradas = sorted(entradas)      # ordem fixa: o sorteio só depende da semente

        n = len(dados["intrusos"])
        if len(entradas) >= n:
            posicoes = rng.sample(entradas, n)               # intrusos em sítios diferentes
        else:
            posicoes = [rng.choice(entradas) for _ in range(n)]

        for intruso, posicao in zip(dados["intrusos"], posicoes):
            intruso["posicao"] = posicao
            intruso["tempo_entrada"] = intruso.get("tempo_entrada", 0) + rng.randint(0, atraso_maximo)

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
        # Drones movem-se sempre; intrusos só enquanto estão ativos
        # (um capturado ou fugido já não se mexe).
        if id_agente in self.intrusos:
            return self.intrusos[id_agente].estado == "ativo"
        return self.drones[id_agente].estado != "sem_energia"# drones sem energia nao se mexem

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
        vizinhos = self.ambiente.vizinhos(origem)   # só ligações abertas neste instante

        if destino not in vizinhos:
            # Porta fechada/barreira ativa (ou nó inexistente): o agente espera e volta
            # a tentar no passo seguinte. O replaneamento fica para um ponto posterior da Fase 3.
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
            agente.energia_atual -=gasto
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


    def _atualizar_perseguicao(self):
        if self.estrategia is None:
            return

        drones_parados = [
            drone for id_drone, drone in self.drones.items()
            if id_drone not in self.movimentos
            and drone.estado != "sem_energia"
        ]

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

        for id_intruso, posicao in detetados.items():
            intruso = self.intrusos[id_intruso]

            if intruso.primeira_detecao is None:
                intruso.primeira_detecao = self.tempo
                self.registo.append((
                    self.tempo,
                    f"{id_intruso} detetado pela primeira vez em {posicao}"
                ))

        planos = self.estrategia.decidir_todos(
            self.ambiente,
            drones_parados,
            em_transito=[
                d for d in self.movimentos if d in self.drones
            ]
        )

        for drone in drones_parados:
            plano = planos.get(drone.id)

            if plano is not None:
                tipo = plano.get("tipo", "perseguir")
                drone.tarefa = f"{tipo}: {plano['alvo']}"

                self.atribuir_percurso(drone.id, plano["caminho"])
            else:
                drone.tarefa = None
                self.percursos[drone.id] = []
                self.bloqueados.discard(drone.id)
        

    def passo(self, mostrar=False):
        # Um passo de simulação (ver a ordem no topo do ficheiro).
        self._resolver_intrusos()
        self._atualizar_perseguicao()
        self._iniciar_travessias()

        self.tempo += 1
        self._contar_passos_drones()
        self._aplicar_eventos()
        self._capturar_em_corredores()
        self._avancar_travessias()
        self._resolver_intrusos()
        
        if mostrar:
            self.mostrar_estado()
            
    def _ficar_sem_energia(self, drone, motivo):
        drone.estado = "sem_energia"
        self.percursos[drone.id] = []
        drone.tarefa = None
        self.registo.append((self.tempo, f"{drone.id} ficou sem energia em {drone.posicao} ({motivo})"))
        
    
    def _contar_passos_drones(self):
        # Contabilidade de cada passo, por drone:
        #   - em movimento: +1 passo em movimento (a energia já foi gasta ao entrar na aresta);
        #   - parado: +1 passo parado e gasta consumo_parado.
        # Um drone que ainda nunca se mexeu está "em terra": não gasta nem custa nada.
        for drone in self.drones.values():
            if drone.estado == "sem_energia" or not drone.foi_ativado:
                continue
            if drone.id in self.movimentos:
                drone.passos_movimento += 1
            else:
                drone.passos_parado += 1
                drone.energia_atual = max(0, drone.energia_atual - drone.consumo_parado)
                if drone.energia_atual == 0:
                    self._ficar_sem_energia(drone, "bateria esgotada")

           
    def _custo_drone(self, drone):
        # Custo operacional (fórmula da Fase 1)
        if not drone.foi_ativado:
            return 0
        return (drone.custo_ativacao
                + drone.custo_voo * drone.passos_movimento
                + drone.custo_parado * drone.passos_parado
                + drone.custo_recarga * drone.numero_recargas)
        
         
    
    def _locais_sem_saida(self):
        # Conjunto dos nós que NÃO têm caminho (com as ligações abertas agora) até uma saída
        return {no for no in self.ambiente.grafo if not self.ambiente.existe_rota_saida(no)}

    def _alterar_ligacao(self, evento, valor):
        if evento["tipo"] == "porta":
            self.ambiente.alterar_porta(evento["origem"], evento["destino"], valor)
        else:
            self.ambiente.alterar_barreira(evento["origem"], evento["destino"], valor)

    def _aplicar_eventos(self):
        # Aplica os eventos agendados para este instante (ou já atrasados).
        while self.eventos and self.eventos[0]["tempo"] <= self.tempo:
            evento = self.eventos.pop(0)
            tipo = evento["tipo"]
            ligacao = f"{evento['origem']}-{evento['destino']}"
            chave = frozenset((evento["origem"], evento["destino"]))

            if tipo == "porta":
                novo = evento["aberta"]
                antigo = self.ambiente.portas.get(chave)
            else:
                novo = evento["ativa"]
                antigo = self.ambiente.barreiras.get(chave)

            if antigo == novo:
                self.registo.append((self.tempo, f"{tipo} {ligacao}: evento sem efeito (já estava assim)"))
                continue

            sem_saida_antes = self._locais_sem_saida()
            self._alterar_ligacao(evento, novo)

            # Garantia do enunciado: o evento não pode deixar locais sem rota de evacuação
            if self._locais_sem_saida() - sem_saida_antes:
                self._alterar_ligacao(evento, antigo)   # desfazer
                self.registo.append((self.tempo, f"{tipo} {ligacao}: evento recusado "
                                                 f"(deixaria locais sem rota de evacuação)"))
                continue

            if tipo == "porta":
                texto = "abriu" if novo else "fechou"
            else:
                texto = "ativada" if novo else "desativada"
            self.registo.append((self.tempo, f"{tipo} {ligacao} {texto}"))
            
    def _capturar_em_corredores(self):
        #drone e intruso na mesma aresta, em sentidos contrarios
        #cruzam-se no corredor, entao intruso e capturado
        for id_intruso, intruso in self.intrusos.items():
            mov_intruso = self.movimentos.get(id_intruso)
            if intruso.estado != "ativo" or mov_intruso is None:
                continue # so interessam intrusos ativos 
            
            for id_drone in self.drones:
                mov_drone = self.movimentos.get(id_drone)
                if(mov_drone is not None 
                    and mov_drone["origem"] == mov_intruso["destino"]
                    and mov_drone["destino"] == mov_intruso["origem"]):
                    intruso.estado = "capturado"
                    intruso.tempo_resolucao = self.tempo
                    intruso.capturado_por = id_drone
                    #o intruso para, ou seja, cancela a travessia e o resto do percurso
                    del self.movimentos[id_intruso]
                    self.percursos.pop(id_intruso, None)
                    self.bloqueados.discard(id_intruso)
                    self.registo.append((
                        self.tempo,
                        f"{id_intruso} capturado por {id_drone} no corredor "
                        f"{mov_intruso['origem']}--{mov_intruso['destino']}"
                    ))
                    break
    
    
    def _locais_bens_disponiveis(self):
        #nos onde ainda ha um bem por recolher
        return {bem["local"] for bem in self.ambiente.bens.values() if bem["disponivel"]}
    
    
    def _drones_visiveis(self, intruso):
        # {posição do drone: nº de saltos} para os drones que o intruso vê.
        # Mesma regra dos drones: até 'alcance_deteccao' saltos, portas fechadas tapam a vista.
        # (um drone em trânsito conta como estando no nó de onde partiu)
        visiveis = saltos_ate(self.ambiente, intruso.posicao, intruso.alcance_deteccao)
        return {d.posicao: visiveis[d.posicao]
                for d in self.drones.values() 
                if d.posicao in visiveis and d.estado != "sem_energia"}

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


    def _caminho_ganancioso(self, intruso, locais):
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


    def _planear_intruso(self, id_intruso):
        # Escolhe o próximo destino de um intruso parado num nó, conforme o perfil:
        #   - ainda quer bens (menos do que max_bens e não desistiu) e há bens -> um bem
        #   - caso contrário -> a saída mais próxima
        # O cauteloso (evita_drones) calcula caminhos que contornam os drones que vê.
        intruso = self.intrusos[id_intruso]
        resultado = None

        quer_bens = (len(intruso.bens_recolhidos) < intruso.max_bens
                     and not intruso.a_fugir)
        if quer_bens:
            locais = self._locais_bens_disponiveis()
            if locais:
                if intruso.evita_drones:
                    resultado = self._caminho_seguro(intruso, locais)   # o mais perto, com segurança
                else:
                    resultado = self._caminho_ganancioso(intruso, locais)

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
            elif intruso.posicao in self.ambiente.saidas and intruso.objetivo == "saida":
                intruso.estado = "fugido"
                self.registo.append((self.tempo, f"{id_intruso} fugiu por {intruso.posicao}"))
            else:
                #Recolher um primeiro bem disponivel neste nó
                if len(intruso.bens_recolhidos) < intruso.max_bens and not intruso.a_fugir:
                    for id_bem, bem in self.ambiente.bens.items():
                        if (bem["local"] == intruso.posicao
                                and bem["disponivel"] 
                                and self.ambiente.recolher_bem(id_bem, intruso.posicao)):
                            intruso.bens_recolhidos.append(id_bem)
                            intruso.tempo_recolha = self.tempo # marca o tempo em que o bem foi recolhido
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
                            f"{id_intruso} vê um drone muito perto: desiste e foge"))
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

            self.percursos.pop(id_intruso, None)
            self.bloqueados.discard(id_intruso)



    def tem_percursos_pendentes(self):
        # True se algum agente ainda está a atravessar uma aresta ou tem nós por visitar
        return bool(self.movimentos) or any(self.percursos.values())
    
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
            por_intruso[id_intruso] = {
                "estado": estado,
                "tempo_ate_resolver": tempo_ate_resolver,
                "tempo_ate_detecao": tempo_ate_detecao,
                "capturado_por": intruso.capturado_por,
                "bens": list(intruso.bens_recolhidos),
                "valor_bens": sum(valor_bem[b] for b in intruso.bens_recolhidos),
            }
            
        por_drone = {
            id_drone: {
                "estado": drone.estado,
                "energia_final": drone.energia_atual,
                "energia_max": drone.energia_max,
                "passos_movimento": drone.passos_movimento,
                "passos_parado": drone.passos_parado,
                "recargas": drone.numero_recargas,
                "custo": self._custo_drone(drone),
            }
            for id_drone, drone in self.drones.items()
        }
        custo_total = sum(d["custo"] for d in por_drone.values())
            
        capturados = [d for d in por_intruso.values() if d["estado"] == "capturado"]
        fugidos = [d for d in por_intruso.values() if d["estado"] == "fugido"]
        nao_resolvidos = [d for d in por_intruso.values() if d["estado"] == "nao_resolvido"]
        total = len(por_intruso)
        if total > 0 and len(capturados) == total:
            resultado = "sucesso total"
        elif capturados:
            resultado = "sucesso parcial"
        else:
            resultado = "falha"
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
            "valor_perdido": sum(d["valor_bens"] for d in fugidos),
            "valor_recuperado": sum(d["valor_bens"] for d in capturados),
            "valor_em_posse": sum(d["valor_bens"] for d in nao_resolvidos),
            "valor_nunca_recolhido": sum(b["valor"] for b in self.ambiente.bens.values()
                                         if b["disponivel"]),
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
        self._aplicar_eventos()#eventos marcados para o instante 0
        self._resolver_intrusos()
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

        # Agentes em trânsito não aparecem em nenhum nó: são listados por baixo do mapa
        pos_drones = {}
        for id_drone, drone in self.drones.items():
            if id_drone not in self.movimentos:
                pos_drones.setdefault(drone.posicao, []).append(id_drone) # lista de drones no mesmo nó

        pos_intrusos = {}
        for id_intruso, intruso in self.intrusos.items():
            resolvido_agora = ( # server para poder mostrar intrusos que acabaram de ser resolvidos (capturados/fugidos) no mesmo passo
                getattr(intruso, "tempo_resolucao", None) == self.tempo
            )
            if ((intruso.estado == "ativo" or resolvido_agora)
                    and id_intruso not in self.movimentos):
                pos_intrusos.setdefault(intruso.posicao, []).append(id_intruso) # lista de intrusos no mesmo nó
        bens = {b["local"] for b in self.ambiente.bens.values() if b["disponivel"]}
        recargas = {e["local"] for e in self.ambiente.estacoes.values()}

        nos_a_carregar = set()

        for estacao in self.ambiente.estacoes.values():
            id_drone = estacao["drone_a_carregar"]

            if (estacao["disponivel"] 
                and id_drone is self.drones 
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

        if self._e_grelha():
            imprimir_mapa(self.ambiente, pos_drones, pos_intrusos, bens,
                          self.ambiente.saidas, recargas, self.movimentos, 
                          nos_a_carregar, nos_com_recolha, intrusos_com_bens)
            self.mostrar_legenda()
        else:
            print("Drones:  ", {i: d.posicao for i, d in self.drones.items()})
            print("Intrusos:", {k: i.posicao for k, i in self.intrusos.items()})

        print("\nAlvos dos drones")
        for id_drone, drone in sorted(self.drones.items()):
            alvo = drone.tarefa if drone.tarefa is not None else "Sem alvo"
            print(f"  {AZUL}{id_drone}{RESET} → {alvo}")



    @staticmethod
    def mostrar_legenda():
        print(f"{AZUL}DR{RESET} - Drone   {VERMELHO}IN{RESET} - Intruso   "
              f"{LARANJA}IN{RESET} - Intruso com bem, a fugir   "
              f"{AMARELO}B{RESET} - Bem   {VERDE}S{RESET} - Saída   "
              f"{AZUL_CLARO}R{RESET} - Estação de recarga")
        print(f"{FUNDO_VERDE}{BRANCO}CAPT{RESET} - Intruso capturado   "
              f"{FUNDO_VERMELHO}{BRANCO}FUGA{RESET} - Intruso fugido   "
              f"{FUNDO_DOURADO}{BRANCO} I {RESET} - Intruso recolheu um bem   "
              f"{AZUL_CLARO}D{RESET} - Drone a carregar")
        print(f"{CINZENTO}─3─{RESET} - Ligação e comprimento   "
              f"{VERDE}─3─{RESET} - Porta aberta   "
              f"{VERMELHO}X3{RESET} - Porta fechada   "
              f"{AMARELO}─3─ / X3{RESET} - Barreira inativa / ativa")
