# TESTES DO CICLO DA SIMULAÇÃO (Fase 3, ponto 1: tempo + movimento por velocidade)
# Correr a partir da pasta do projeto:   python3 -m unittest discover -s testes -v
#
# Os testes de captura, fuga, recolha, energia, recarga, perfis, eventos e
# replaneamento serão acrescentados quando essas funcionalidades existirem.

import os
from contextlib import redirect_stdout
from io import StringIO
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from ambiente import Ambiente
from agentes import Drone, Intruso
from procura import a_estrela, custo_caminho
from simulacao import Simulacao, FUNDO_VERDE, BRANCO, RESET
from coordenacao import saltos_ate, CoordenacaoCooperativa

RAIZ = os.path.join(os.path.dirname(__file__), "..")


def mapa():
    # A --3-- B --4-- C --2-- D      (porta em B-C)
    a = Ambiente()
    a.adicionar_ligacao("A", "B", 3)
    a.adicionar_ligacao("B", "C", 4)
    a.adicionar_ligacao("C", "D", 2)
    a.adicionar_porta("B", "C", True)
    return a


def drone(id, pos, velocidade=1):
    return Drone(id, pos, velocidade, 100, 100, 2, 0.5, 10, 5, 2, 0.5, 1)


def intruso(id, pos, velocidade=1, perfil="recolhedor"):
    return Intruso(id, pos, velocidade, perfil)


def sim(drones=(), intrusos=(), duracao=100, ambiente=None, perseguicao= False):
    return Simulacao(ambiente or mapa(), list(drones), list(intrusos), duracao, perseguicao=perseguicao)


class TestUltrapassagem(unittest.TestCase):
    def perseguicao(self, velocidade_drone, velocidade_intruso):
        a = Ambiente()
        a.adicionar_ligacao("A", "B", 1)
        a.adicionar_ligacao("B", "C", 12)
        s = sim([drone("DR", "A", velocidade_drone)],
                [intruso("I", "B", velocidade_intruso)], ambiente=a)
        s.atribuir_percurso("DR", ["A", "B", "C"])
        s.atribuir_percurso("I", ["B", "C"])
        s.passo()  # O intruso começa a travessia um passo antes do drone.
        return s

    def test_ultrapassa_entre_dois_instantes(self):
        s = self.perseguicao(3, 1)
        s.passo()
        self.assertEqual(s.intrusos["I"].estado, "capturado")
        self.assertEqual(s.capturas_nas_arestas["I"], frozenset(("B", "C")))
        self.assertNotIn("I", s.movimentos)
        self.assertIn("DR", s.movimentos)

    def test_so_captura_quando_alcanca_a_meio_da_aresta(self):
        s = self.perseguicao(3, 2)
        s.passo()
        self.assertEqual(s.intrusos["I"].estado, "ativo")
        s.passo()
        self.assertEqual(s.intrusos["I"].tempo_resolucao, 3)
        self.assertIn("I", s.capturas_nas_arestas)

    def test_sem_ultrapassagem_nao_captura(self):
        for velocidade in (1, 2):
            with self.subTest(velocidade=velocidade):
                s = self.perseguicao(velocidade, 2)
                for _ in range(5):
                    s.passo()
                self.assertEqual(s.intrusos["I"].estado, "ativo")

    def test_chegada_simultanea_conta_como_captura_no_no(self):
        s = self.perseguicao(4, 3)
        for _ in range(3):
            s.passo()
        self.assertEqual(s.intrusos["I"].estado, "capturado")
        self.assertEqual(s.intrusos["I"].posicao, "C")
        self.assertNotIn("I", s.capturas_nas_arestas)


class TestBensLargados(unittest.TestCase):
    def test_captura_larga_toda_a_carga_no_no_e_mantem_valores(self):
        a = mapa()
        i = intruso("I", "B")
        for nome, local, valor in [("X", "A", 30), ("Y", "C", 50)]:
            a.adicionar_bem(nome, local, valor)
            a.recolher_bem(nome, local)
            i.bens_recolhidos.append(nome)
        a.adicionar_bem("Z", "D", 10)
        s = sim([drone("DR", "B")], [i], ambiente=a)
        s.executar()
        self.assertEqual(i.bens_recolhidos, [])
        for nome in ("X", "Y"):
            self.assertTrue(a.bens[nome]["disponivel"])
            self.assertEqual(a.bens[nome]["local"], "B")
        r = s.resultados()
        self.assertEqual(r["valor_recuperado"], 80)
        self.assertEqual(r["valor_nunca_recolhido"], 10)

    def test_corredor_larga_no_ultimo_no_do_intruso(self):
        a = mapa()
        a.adicionar_bem("X", "A", 40)
        a.recolher_bem("X", "A")
        i = intruso("I", "B")
        i.bens_recolhidos.append("X")
        s = sim([drone("DR", "C")], [i], ambiente=a)
        s.atribuir_percurso("I", ["B", "C"])
        s.atribuir_percurso("DR", ["C", "B"])
        s.passo()
        self.assertIn("I", s.capturas_nas_arestas)
        self.assertEqual(a.bens["X"]["local"], "B")
        self.assertTrue(a.bens["X"]["disponivel"])
        self.assertEqual(i.bens_recolhidos, [])

    def test_nova_recolha_e_fuga_nao_contam_como_recuperacao(self):
        a = mapa()
        a.adicionar_bem("X", "A", 40)
        a.adicionar_saida("D")
        a.recolher_bem("X", "A")
        i, j = intruso("I", "B"), intruso("J", "B", 4)
        i.bens_recolhidos.append("X")
        j.tempo_entrada = 1
        s = sim([drone("DR", "B", 4)], [i, j], ambiente=a)
        s.atribuir_percurso("DR", ["B", "A"])
        s.passo()
        self.assertEqual(j.bens_recolhidos, ["X"])
        self.assertEqual(s.resultados()["valor_em_posse"], 40)
        self.assertEqual(s.resultados()["valor_recuperado"], 0)
        s.executar()
        r = s.resultados()
        self.assertEqual((r["valor_perdido"], r["valor_recuperado"]), (40, 0))
        self.assertEqual(r["bens_protegidos"], 0)

    def test_recuperacoes_repetidas_contam_uma_vez(self):
        a = mapa()
        a.adicionar_bem("X", "A", 40)
        a.recolher_bem("X", "A")
        i, j = intruso("I", "B"), intruso("J", "B", 4)
        i.bens_recolhidos.append("X")
        j.tempo_entrada = 1
        a.adicionar_saida("D")
        s = sim([drone("DR", "B", 4), drone("DR2", "C")], [i, j], ambiente=a)
        s.atribuir_percurso("DR", ["B", "A"])
        s.executar()
        self.assertEqual(a.bens["X"]["local"], "C")
        self.assertEqual(i.bens_largados, ["X"])
        self.assertEqual(j.bens_largados, ["X"])
        self.assertEqual(s.resultados()["valor_recuperado"], 40)
        self.assertEqual(s.resultados()["valor_nunca_recolhido"], 0)


class TestClassificacao(unittest.TestCase):
    def missao(self, valores=(100, 1)):
        a = mapa()
        for i, valor in enumerate(valores):
            a.adicionar_bem(f"B{i}", "A", valor)
        return sim([], [intruso("I1", "A"), intruso("I2", "D")], ambiente=a)

    def test_quatro_resultados_por_quantidade_e_capturas(self):
        for estados, bens, esperado in [
                (("capturado", "capturado"), ["B0"], "sucesso total"),
                (("fugido", "capturado"), [], "sucesso parcial"),
                (("fugido", "fugido"), [], "sucesso parcial"),
                (("fugido", "capturado"), ["B1"], "falhanço parcial"),
                (("fugido", "capturado"), ["B0", "B1"], "falhanço")]:
            with self.subTest(estados=estados, bens=bens):
                s = self.missao()
                for i, estado in zip(s.intrusos.values(), estados):
                    i.estado = estado
                    i.tempo_resolucao = 0
                for bem in bens:
                    s.ambiente.recolher_bem(bem, "A")
                    s.intrusos["I1"].bens_recolhidos.append(bem)
                r = s.resultados()
                self.assertEqual(r["resultado"], esperado)
                if estados[0] == "capturado":
                    self.assertEqual(r["valor_recuperado"], 100)
                    self.assertEqual(r["bens_protegidos"], 2)

    def test_limite_de_tempo_separa_bens_em_posse_de_perdidos(self):
        s = self.missao()
        s.intrusos["I1"].estado = "fugido"
        s.intrusos["I1"].tempo_resolucao = 0
        s.ambiente.recolher_bem("B0", "A")
        s.intrusos["I1"].bens_recolhidos.append("B0")
        self.assertEqual(s.resultados()["resultado"], "em curso")
        s.tempo = s.duracao_maxima
        self.assertEqual(s.resultados()["resultado"], "falhanço parcial")
        s.ambiente.recolher_bem("B1", "A")
        s.intrusos["I2"].bens_recolhidos.append("B1")
        r = s.resultados()
        self.assertEqual(r["resultado"], "falhanço")
        self.assertEqual((r["bens_perdidos"], r["bens_em_posse"], r["bens_protegidos"]), (1, 1, 0))
        self.assertEqual((r["valor_perdido"], r["valor_em_posse"]), (100, 1))

    def test_sem_bens_ou_sem_entradas(self):
        s = self.missao(())
        s.tempo = s.duracao_maxima
        self.assertEqual(s.resultados()["resultado"], "sucesso parcial")
        for i in s.intrusos.values():
            i.estado = "capturado"
            i.tempo_resolucao = 1
        self.assertEqual(s.resultados()["resultado"], "sucesso total")
        self.assertEqual(sim().resultados()["resultado"], "sucesso parcial")


class TestObservacao(unittest.TestCase):
    def test_instante_zero_e_alcance_em_arestas(self):
        s = sim([drone("DR1", "A")])
        s.executar(max_passos=0)
        self.assertEqual(s.ultima_observacao, {"A": 0, "B": 0, "C": 0, "D": None})

    def test_travessia_preserva_historico_e_chegada_atualiza(self):
        d = drone("DR1", "A")
        d.alcance_deteccao = 1
        s = sim([d])
        s.atribuir_percurso("DR1", ["A", "B"])
        s.passo()
        s.passo()
        self.assertEqual(s.ultima_observacao, {"A": 0, "B": 0, "C": None, "D": None})
        s.passo()
        self.assertEqual(s.ultima_observacao, {"A": 3, "B": 3, "C": 3, "D": None})

    def test_cobertura_atravessa_barreira_apenas_com_porta_aberta(self):
        a = mapa()
        a.adicionar_barreira("C", "D", True)
        d = drone("DR1", "A")
        d.alcance_deteccao = 3
        eventos = [dict(tempo=t, tipo="porta", origem="B", destino="C", aberta=aberta)
                   for t, aberta in [(0, False), (1, True), (2, False)]]
        s = Simulacao(a, [d], [], perseguicao=False, eventos=eventos)
        s.executar(max_passos=0)
        self.assertIsNone(s.ultima_observacao["C"])
        s.passo()
        s.passo()
        self.assertEqual(s.ultima_observacao, {"A": 2, "B": 2, "C": 1, "D": 1})

    def test_equipa_partilha_observacoes_apenas_de_drones_disponiveis(self):
        d1, d2 = drone("DR1", "A"), drone("DR2", "D")
        s = sim([d1, d2])
        s.executar(max_passos=0)
        self.assertEqual(s.ultima_observacao, dict.fromkeys("ABCD", 0))
        d1.estado = "sem_energia"
        s.passo()
        self.assertEqual(s.ultima_observacao, {"A": 0, "B": 1, "C": 1, "D": 1})
        d2.estado = "a_carregar"
        s._registar_observacoes()
        self.assertEqual(s._drones_disponiveis_no_no(), [])


class TestSentinela(unittest.TestCase):
    def test_vigia_sem_voar_e_regressa_apos_captura(self):
        a = Ambiente()
        a.adicionar_ligacao("A", "B")
        d = drone("DR1", "A")
        i = intruso("IN1", "B")
        i.tempo_entrada = 1
        outro = intruso("IN2", "B")
        outro.tempo_entrada = 10
        s = Simulacao(a, [d], [i, outro])
        s.passo()
        self.assertFalse(d.foi_ativado)
        self.assertEqual(d.tarefa, "vigia A")
        s.passo()
        self.assertEqual((i.estado, d.posicao), ("capturado", "B"))
        s.passo()
        self.assertEqual((d.posicao, d.tarefa), ("A", "vigia A"))
        self.assertEqual(d.passos_movimento, 2)
        self.assertIsNone(d.alvo)

    def test_apos_recarga_volta_ao_posto(self):
        a = Ambiente()
        a.adicionar_ligacao("A", "B")
        a.adicionar_estacao("R1", "B")
        d = drone("DR1", "A")
        d.energia_atual = 10
        s = Simulacao(a, [d], [])
        s.passo()
        self.assertEqual((d.estado, d.posicao), ("a_carregar", "B"))
        for _ in range(10):
            s.passo()
        self.assertEqual((d.energia_atual, d.estado), (100, "disponivel"))
        s.passo()
        self.assertEqual((d.posicao, d.energia_atual), ("A", 98))

    def test_novo_alvo_interrompe_regresso_no_proximo_no(self):
        a = Ambiente()
        a.adicionar_ligacao("A", "B")
        a.adicionar_ligacao("B", "C", 2)
        a.adicionar_ligacao("B", "D", 2)
        d = drone("DR1", "A")
        d.posicao = "C"
        i = intruso("IN1", "D")
        i.tempo_entrada = 1
        s = Simulacao(a, [d], [i])
        s.passo()
        self.assertEqual(d.tarefa, "volta a A")
        s.passo()
        self.assertEqual(d.posicao, "B")
        s.passo()
        self.assertEqual((d.alvo, s.movimentos[d.id]["destino"]), ("IN1", "D"))

    def test_espera_pela_porta_e_sobrevoa_barreira(self):
        a = Ambiente()
        a.adicionar_ligacao("A", "B")
        a.adicionar_porta("A", "B", False)
        a.adicionar_barreira("A", "B", True)
        d = drone("DR1", "A")
        d.posicao = "B"
        s = Simulacao(a, [d], [])
        s.passo()
        self.assertEqual((d.posicao, d.tarefa), ("B", "sem rota para A"))
        a.alterar_porta("A", "B", True)
        s.passo()
        self.assertEqual(d.posicao, "A")

    def test_replaneia_se_a_porta_fechar_durante_o_regresso(self):
        a = Ambiente()
        for u, v in [("A", "B"), ("B", "C"), ("B", "D"), ("D", "A")]:
            a.adicionar_ligacao(u, v)
        a.adicionar_porta("A", "B")
        d = drone("DR1", "A")
        d.posicao = "C"
        s = Simulacao(a, [d], [])
        s.passo()
        self.assertEqual(s.percursos[d.id], ["A"])
        a.alterar_porta("A", "B", False)
        s.passo()
        self.assertEqual(d.posicao, "D")
        s.passo()
        self.assertEqual(d.posicao, "A")
        self.assertEqual(s.estrategia.n_pesquisas, 2)


class TestAlvos(unittest.TestCase):
    def test_intercetor_termina_so_a_aresta_atual_apos_captura(self):
        estrategia = CoordenacaoCooperativa("bfs")
        s = Simulacao.carregar(os.path.join(RAIZ, "cenarios_antigos", "03_cooperacao.json"), estrategia)
        s.executar(max_passos=2)
        self.assertEqual(s.drones["DR3"].alvo, "IN1")
        s.passo()
        self.assertEqual(s.intrusos["IN1"].estado, "capturado")
        self.assertIsNone(s.drones["DR1"].tarefa)
        self.assertIsNone(s.drones["DR3"].tarefa)
        self.assertNotIn("IN1", estrategia.conhecimento)
        self.assertNotIn("DR3", estrategia.planos)
        self.assertEqual(s.percursos["DR3"], ["B2"])
        s.passo()
        self.assertEqual(s.drones["DR3"].posicao, "B2")
        self.assertEqual(s.percursos["DR3"], [])

    def test_fuga_liberta_perseguidor_em_transito(self):
        a = Ambiente()
        a.adicionar_ligacao("A", "B", 3)
        a.adicionar_ligacao("B", "C", 1)
        a.adicionar_saida("C")
        d = drone("DR1", "A")
        s = Simulacao(a, [d], [intruso("IN1", "B")])
        s.passo()
        self.assertEqual(s.intrusos["IN1"].estado, "fugido")
        self.assertIsNone(d.tarefa)
        self.assertIsNone(d.alvo)
        self.assertIn(d.id, s.movimentos)

    def test_captura_no_corredor_limpa_alvo_no_mesmo_passo(self):
        s = Simulacao.carregar(os.path.join(RAIZ, "cenarios_antigos", "02_dinamico.json"))
        s.passo()
        self.assertIn("IN1", s.capturas_nas_arestas)
        self.assertNotIn("IN1", s.estrategia.velocidades_detetadas)
        self.assertTrue(all(d.alvo != "IN1" for d in s.drones.values()))


class TestCapturaNoMapa(unittest.TestCase):
    def test_captura_so_na_aresta_e_so_no_passo_do_encontro(self):
        marca = f"{FUNDO_VERDE}{BRANCO}CAPT{RESET}"
        for destino, comprimento in [("A2", 2), ("B1", 1)]:
            with self.subTest(destino=destino):
                a = Ambiente()
                a.adicionar_ligacao("A1", destino, comprimento)
                s = sim([drone("DR1", destino)], [intruso("IN1", "A1")], ambiente=a)
                s.atribuir_percurso("DR1", [destino, "A1"])
                s.atribuir_percurso("IN1", ["A1", destino])
                with redirect_stdout(StringIO()) as saida:
                    s.passo(mostrar=True)
                mapa = saida.getvalue().split(" - Drone   ")[0]
                self.assertEqual(mapa.count(marca), 1)
                self.assertNotIn("IN1", mapa)
                if destino == "A2":
                    self.assertIn(f"|{marca} |", mapa)
                else:
                    self.assertIn(f"    {marca}      ", mapa)
                with redirect_stdout(StringIO()) as seguinte:
                    s.passo(mostrar=True)
                self.assertNotIn(marca, seguinte.getvalue().split(" - Drone   ")[0])


class TestTempo(unittest.TestCase):
    def test_tempo_comeca_em_zero_e_avanca_um_por_passo(self):
        s = sim([drone("DR1", "A")])
        self.assertEqual(s.tempo, 0)
        s.passo()
        s.passo()
        self.assertEqual(s.tempo, 2)

    def test_ids_repetidos_sao_rejeitados(self):
        with self.assertRaises(ValueError):
            sim([drone("X1", "A")], [intruso("X1", "B")])


class TestVelocidade(unittest.TestCase):
    def test_travessia_demora_ceil_comprimento_sobre_velocidade(self):
        # A-B tem comprimento 3: velocidade 1 -> 3 passos; velocidade 2 -> ceil(1.5)=2; velocidade 3 -> 1
        for velocidade, esperado in [(1, 3), (2, 2), (3, 1)]:
            s = sim([drone("DR1", "A", velocidade)])
            s.atribuir_percurso("DR1", ["A", "B"])
            while s.drones["DR1"].posicao != "B":
                s.passo()
            self.assertEqual(s.tempo, esperado, f"velocidade {velocidade}")

    def test_posicao_so_muda_na_chegada(self):
        s = sim([drone("DR1", "A")])
        s.atribuir_percurso("DR1", ["A", "B"])
        s.passo()
        s.passo()
        self.assertEqual(s.drones["DR1"].posicao, "A")      # ainda em trânsito
        self.assertIn("DR1", s.movimentos)
        s.passo()
        self.assertEqual(s.drones["DR1"].posicao, "B")
        self.assertNotIn("DR1", s.movimentos)

    def test_percurso_com_varias_arestas_soma_os_custos(self):
        # O tempo total simulado tem de coincidir com o g(n) calculado pelo A* (mesma unidade)
        # (o intruso parado mantém a missão ativa: sem intrusos ativos a missão já terminou)
        s = sim([drone("DR1", "A", velocidade=2)], [intruso("IN1", "D")])
        r = a_estrela(s.ambiente, "A", "D", 2)
        s.atribuir_percurso("DR1", r["caminho"])
        s.executar(ate_percursos_acabarem=True)
        self.assertEqual(s.drones["DR1"].posicao, "D")
        self.assertEqual(s.tempo, r["custo"])
        self.assertEqual(s.tempo, custo_caminho(s.ambiente, r["caminho"], 2))

    def test_velocidades_diferentes_chegam_em_tempos_diferentes(self):
        # Dois drones (um intruso no mesmo nó de um drone seria logo capturado)
        s = sim([drone("DR1", "A", 3), drone("DR2", "A", 1)])
        s.atribuir_percurso("DR1", ["A", "B"])
        s.atribuir_percurso("DR2", ["A", "B"])
        s.passo()
        self.assertEqual(s.drones["DR1"].posicao, "B")       # 1 passo
        self.assertEqual(s.drones["DR2"].posicao, "A")       # ainda a andar
        s.passo()
        s.passo()
        self.assertEqual(s.drones["DR2"].posicao, "B")       # 3 passos

    def test_intruso_e_drone_movem_se_em_simultaneo(self):
        s = sim([drone("DR1", "D")], [intruso("IN1", "A")])
        s.atribuir_percurso("DR1", ["D", "C"])
        s.atribuir_percurso("IN1", ["A", "B"])
        s.passo()# as travessias comecam no passo seguinte, todas ao mesmo tempo
        self.assertEqual(set(s.movimentos), {"DR1", "IN1"})


class TestPercursos(unittest.TestCase):
    def test_caminho_tem_de_comecar_onde_o_agente_decide(self):
        s = sim([drone("DR1", "A")])
        with self.assertRaises(ValueError):
            s.atribuir_percurso("DR1", ["B", "C"])

    def test_caminho_vazio_e_agente_desconhecido(self):
        s = sim([drone("DR1", "A")])
        with self.assertRaises(ValueError):
            s.atribuir_percurso("DR1", [])
        with self.assertRaises(ValueError):
            s.atribuir_percurso("XX", ["A", "B"])

    def test_atribuir_nao_altera_a_lista_do_chamador(self):
        s = sim([drone("DR1", "A")])
        caminho = ["A", "B", "C"]
        s.atribuir_percurso("DR1", caminho)
        s.executar(ate_percursos_acabarem=True)
        self.assertEqual(caminho, ["A", "B", "C"])

    def test_ponto_de_decisao_em_transito_e_o_destino(self):
        s = sim([drone("DR1", "A")], [intruso("IN1", "D")])
        s.atribuir_percurso("DR1", ["A", "B"])
        s.passo()
        self.assertEqual(s.ponto_de_decisao("DR1"), "B")
        # novo percurso a meio da aresta: tem de começar em B
        s.atribuir_percurso("DR1", ["B", "C"])
        s.executar(ate_percursos_acabarem=True)
        self.assertEqual(s.drones["DR1"].posicao, "C")

    def test_percurso_de_um_so_no_nao_faz_nada(self):
        s = sim([drone("DR1", "A")])
        s.atribuir_percurso("DR1", ["A"])
        self.assertFalse(s.tem_percursos_pendentes())


class TestBloqueios(unittest.TestCase):
    def test_porta_fechada_faz_o_agente_esperar_e_depois_continuar(self):
        s = sim([drone("DR1", "B")])
        s.ambiente.alterar_porta("B", "C", False)
        s.atribuir_percurso("DR1", ["B", "C"])
        self.assertNotIn("DR1", s.movimentos)
        s.passo()
        s.passo()
        self.assertEqual(s.drones["DR1"].posicao, "B")
        self.assertIn("DR1", s.bloqueados)

        s.ambiente.alterar_porta("B", "C", True)           # a porta abre
        s.passo()                                          # começa a travessia (comp. 4, vel. 1)
        self.assertNotIn("DR1", s.bloqueados)
        for _ in range(4):
            s.passo()
        self.assertEqual(s.drones["DR1"].posicao, "C")

    def test_bloqueio_e_registado_uma_so_vez(self):
        s = sim([drone("DR1", "B")])
        s.ambiente.alterar_porta("B", "C", False)
        s.atribuir_percurso("DR1", ["B", "C"])
        for _ in range(5):
            s.passo()
        bloqueios = [t for t in s.registo if "bloqueado" in t[1]]
        self.assertEqual(len(bloqueios), 1)

    def test_drone_sobrevoa_barreira_com_duracao_e_consumo_normais(self):
        s = sim([drone("DR1", "C")])
        s.ambiente.adicionar_barreira("C", "D", True)
        s.atribuir_percurso("DR1", ["C", "D"])
        s.passo()
        self.assertEqual(s.movimentos["DR1"]["tempo_restante"], 1)
        s.passo()
        self.assertEqual(s.drones["DR1"].posicao, "D")
        self.assertEqual(s.drones["DR1"].energia_atual, 96)
        self.assertNotIn("D", s.ambiente.vizinhos("C"))

    def test_barreira_bloqueia_intruso_ate_desativacao(self):
        s = sim([], [intruso("IN1", "C")])
        s.ambiente.adicionar_barreira("C", "D", True)
        s.atribuir_percurso("IN1", ["C", "D"])
        self.assertFalse(s._tentar_iniciar("IN1"))
        s.ambiente.alterar_barreira("C", "D", False)
        self.assertTrue(s._tentar_iniciar("IN1"))

    def test_porta_fechada_prevalece_sobre_barreira(self):
        s = sim([drone("DR1", "B")], [intruso("IN1", "C")])
        s.ambiente.adicionar_barreira("B", "C", True)
        s.ambiente.alterar_porta("B", "C", False)
        s.atribuir_percurso("DR1", ["B", "C"])
        s.atribuir_percurso("IN1", ["C", "B"])
        self.assertFalse(s._tentar_iniciar("DR1"))
        self.assertFalse(s._tentar_iniciar("IN1"))
        s.ambiente.alterar_porta("B", "C", True)
        self.assertTrue(s._tentar_iniciar("DR1"))
        self.assertFalse(s._tentar_iniciar("IN1"))


class TestFim(unittest.TestCase):
    def test_termina_no_limite_de_tempo(self):
        s = sim([drone("DR1", "A")], [intruso("IN1", "D")], duracao=7)
        self.assertEqual(s.executar(), 7)
        self.assertTrue(s.terminou())

    def test_termina_quando_nao_ha_intrusos_ativos(self):
        s = sim([drone("DR1", "A")], [intruso("IN1", "D")], duracao=50)
        s.intrusos["IN1"].estado = "capturado"
        self.assertTrue(s.terminou())
        self.assertEqual(s.executar(), 0)

    def test_intruso_nao_ativo_nao_se_move(self):
        s = sim([], [intruso("IN1", "A")])
        s.intrusos["IN1"].estado = "fugido"
        s.atribuir_percurso("IN1", ["A", "B"])
        s.passo()
        self.assertEqual(s.intrusos["IN1"].posicao, "A")
        self.assertNotIn("IN1", s.movimentos)

    def test_max_passos(self):
        s = sim([drone("DR1", "A")], [intruso("IN1", "D")], duracao=50)
        self.assertEqual(s.executar(max_passos=4), 4)


class TestEventos(unittest.TestCase):
    def mapa_eventos(self, com_alternativa):
        # A --3-- B --4-- C --2-- D(saída)      (porta em B-C)
        # com_alternativa: ligação extra A --10-- D, para B-C poder fechar
        a = mapa()
        a.adicionar_saida("D")
        if com_alternativa:
            a.adicionar_ligacao("A", "D", 10)
        return a

    def com_eventos(self, ambiente, eventos):
        return Simulacao(ambiente, [], [], 100, perseguicao=False, eventos=eventos)

    def test_porta_fecha_no_instante_do_evento(self):
        ev = [{"tempo": 2, "tipo": "porta", "origem": "B", "destino": "C", "aberta": False}]
        s = self.com_eventos(self.mapa_eventos(True), ev)
        porta = frozenset(("B", "C"))
        s.passo()
        self.assertTrue(s.ambiente.portas[porta])      # t=1: ainda aberta
        s.passo()
        self.assertFalse(s.ambiente.portas[porta])     # t=2: fechou
        self.assertIn((2, "porta B-C fechou"), s.registo)

    def test_evento_que_corta_a_evacuacao_e_recusado(self):
        # Sem a ligação A-D, fechar B-C deixava A e B sem caminho para a saída
        ev = [{"tempo": 1, "tipo": "porta", "origem": "B", "destino": "C", "aberta": False}]
        s = self.com_eventos(self.mapa_eventos(False), ev)
        s.passo()
        self.assertTrue(s.ambiente.portas[frozenset(("B", "C"))])   # continua aberta
        self.assertTrue(any("recusado" in t for _, t in s.registo))
        self.assertFalse(s.alteracoes_do_passo)

    def test_evento_sem_efeito(self):
        ev = [{"tempo": 1, "tipo": "porta", "origem": "B", "destino": "C", "aberta": True}]
        s = self.com_eventos(self.mapa_eventos(True), ev)
        s.passo()
        self.assertTrue(any("sem efeito" in t for _, t in s.registo))
        self.assertFalse(s.alteracoes_do_passo)

    def test_eventos_aparecem_antes_do_mapa_apenas_no_passo_certo(self):
        s = Simulacao.carregar(os.path.join(RAIZ, "cenarios_antigos", "02_dinamico.json"))
        s.passo()
        with redirect_stdout(StringIO()) as porta:
            s.passo(mostrar=True)
        texto = porta.getvalue()
        self.assertLess(texto.index("Eventos do ambiente"), texto.index("Porta B3-C3 abriu"))
        self.assertLess(texto.index("Porta B3-C3 abriu"), texto.index("┌────┐"))
        with redirect_stdout(StringIO()) as sem_eventos:
            s.passo(mostrar=True)
        self.assertNotIn("Eventos do ambiente", sem_eventos.getvalue())

    def test_evento_antigo_nao_ativa_barreira(self):
        a = self.mapa_eventos(True)
        a.adicionar_barreira("C", "D")
        ev = [{"tempo": 1, "tipo": "barreira", "origem": "C", "destino": "D", "ativa": True}]
        s = self.com_eventos(a, ev)
        s.passo()
        self.assertIn("D", a.vizinhos("C"))
        self.assertFalse(s.alteracoes_do_passo)

    def test_cenario_dinamico_carrega_os_eventos(self):
        s = Simulacao.carregar(os.path.join(RAIZ, "cenarios_antigos", "02_dinamico.json"))
        self.assertEqual(len(s.eventos), 5)


class TestReplaneamentoIntrusos(unittest.TestCase):
    def test_intruso_bloqueado_procura_outro_caminho(self):
        # A --3-- B --4-- C(BEM1) --2-- D, porta em B-C, ligação extra A --10-- D
        # e saída S ligada a C (assim o desvio B-A-D-C não passa por nenhuma saída)
        a = mapa()
        a.adicionar_ligacao("A", "D", 10)
        a.adicionar_ligacao("C", "S", 1)
        a.adicionar_saida("S")
        a.adicionar_bem("BEM1", "C", 100)
        s = sim([], [intruso("IN1", "B")], ambiente=a)
        s.atribuir_percurso("IN1", ["B", "C"])
        s.intrusos["IN1"].objetivo = "bem"
        s.ambiente.alterar_porta("B", "C", False)   # a porta fecha à frente do intruso
        s.executar()
        self.assertTrue(any("IN1 replaneia" in t for _, t in s.registo))
        self.assertEqual(s.intrusos["IN1"].bens_recolhidos, ["BEM1"])   # chegou por B-A-D-C
        self.assertEqual(s.intrusos["IN1"].estado, "fugido")


class TestPerfisIntrusos(unittest.TestCase):
    def mapa_dois_bens(self):
        # B(BB=10) --1-- A --1-- M --1-- C(BC=100) --1-- S(saída)
        a = Ambiente()
        a.adicionar_ligacao("A", "B", 1)
        a.adicionar_ligacao("A", "M", 1)
        a.adicionar_ligacao("M", "C", 1)
        a.adicionar_ligacao("C", "S", 1)
        a.adicionar_saida("S")
        a.adicionar_bem("BB", "B", 10)
        a.adicionar_bem("BC", "C", 100)
        return a

    def mapa_com_drone(self):
        # Dois caminhos de A até à saída S:
        #   A --1-- B --1-- X(BEMX) --1-- S        (drone parado em B)
        #   A --1-- C --1-- D --1-- E --1-- S      (caminho seguro, mais longo)
        a = Ambiente()
        for u, v in [("A", "B"), ("B", "X"), ("X", "S"),
                     ("A", "C"), ("C", "D"), ("D", "E"), ("E", "S")]:
            a.adicionar_ligacao(u, v, 1)
        a.adicionar_saida("S")
        a.adicionar_bem("BEMX", "X", 100)
        return a

    def test_perfil_desconhecido_e_rejeitado(self):
        with self.assertRaises(ValueError):
            intruso("IN1", "A", perfil="ninja")

    def test_recolhedor_leva_dois_bens_comecando_pelo_mais_rentavel(self):
        # BC: 100 em 2 passos (50/passo) é melhor do que BB: 10 em 1 passo
        s = sim([], [intruso("IN1", "A", perfil="recolhedor")], ambiente=self.mapa_dois_bens())
        s.executar()
        self.assertEqual(s.intrusos["IN1"].bens_recolhidos, ["BC", "BB"])
        self.assertEqual(s.intrusos["IN1"].estado, "fugido")

    def test_cauteloso_leva_so_o_bem_mais_perto(self):
        s = sim([], [intruso("IN1", "A", perfil="cauteloso")], ambiente=self.mapa_dois_bens())
        s.executar()
        self.assertEqual(s.intrusos["IN1"].bens_recolhidos, ["BB"])
        self.assertEqual(s.intrusos["IN1"].estado, "fugido")

    def test_recolhedor_ignora_o_drone_e_e_capturado(self):
        s = sim([drone("DR1", "B")], [intruso("IN1", "A", perfil="recolhedor")],
                ambiente=self.mapa_com_drone())
        s.executar()
        self.assertEqual(s.intrusos["IN1"].estado, "capturado")

    def test_cauteloso_ve_drone_perto_desiste_e_foge_pelo_caminho_seguro(self):
        s = sim([drone("DR1", "B")], [intruso("IN1", "A", perfil="cauteloso")],
                ambiente=self.mapa_com_drone())
        s.executar()
        self.assertEqual(s.intrusos["IN1"].estado, "fugido")
        self.assertEqual(s.intrusos["IN1"].bens_recolhidos, [])
        self.assertTrue(s.intrusos["IN1"].a_fugir)
        self.assertTrue(any("desiste de procurar bens e foge" in t for _, t in s.registo))

    def test_intruso_ve_drones_dentro_do_alcance(self):
        s = sim([drone("DR1", "C")], [intruso("IN1", "A")])   # A-B-C: 2 saltos
        self.assertEqual(s._drones_visiveis(s.intrusos["IN1"]), {"C": 2})
        s.intrusos["IN1"].alcance_deteccao = 1
        self.assertEqual(s._drones_visiveis(s.intrusos["IN1"]), {})


class TestPercecaoNasArestas(unittest.TestCase):
    def setUp(self):
        self.d = drone("DR1", "C")
        self.i = intruso("IN1", "A", perfil="cauteloso")
        self.s = sim([self.d], [self.i])

    def atravessar(self):
        self.s.atribuir_percurso("DR1", ["C", "B"])
        self.s._iniciar_travessias()

    def test_destino_do_drone_conhecido_desencadeia_fuga(self):
        self.assertEqual(self.s._drones_visiveis(self.i), {"C": 2})
        self.atravessar()
        self.assertEqual(self.s._drones_visiveis(self.i), {"B": 1})
        self.assertEqual(self.d.posicao, "C")
        self.s._resolver_intrusos()
        self.assertTrue(self.i.a_fugir)

    def test_primeira_detecao_nao_acontece_na_aresta(self):
        self.atravessar()
        self.assertEqual(self.s._drones_visiveis(self.i), {})
        self.assertFalse(self.i.drones_conhecidos)

    def test_ambos_os_extremos_tem_de_estar_ao_alcance(self):
        self.s._drones_visiveis(self.i)
        self.atravessar()
        self.i.alcance_deteccao = 1
        self.assertEqual(self.s._drones_visiveis(self.i), {})

    def test_porta_fechada_impede_seguimento_mesmo_com_rota_alternativa(self):
        self.s.ambiente.adicionar_ligacao("A", "C", 3)
        self.s._drones_visiveis(self.i)
        self.atravessar()
        self.s.ambiente.alterar_porta("B", "C", False)
        self.assertEqual(self.s._drones_visiveis(self.i), {})

    def test_esquece_drone_ausente_na_ultima_posicao(self):
        self.s._drones_visiveis(self.i)
        self.i.posicao = "C"
        self.d.posicao = "D"
        self.i.alcance_deteccao = 0
        self.assertEqual(self.s._drones_visiveis(self.i), {})
        self.assertFalse(self.i.drones_conhecidos)


class TestEnergiaECustos(unittest.TestCase):
    # drone(...) tem: energia 100, consumo_movimento 2, consumo_parado 0.5,
    # custo_ativacao 5, custo_voo 2, custo_parado 0.5, custo_recarga 1

    def test_mover_gasta_comprimento_vezes_consumo(self):
        s = sim([drone("DR1", "A")])
        s.atribuir_percurso("DR1", ["A", "B"])     # A-B tem comprimento 3
        s.passo()
        self.assertEqual(s.drones["DR1"].energia_atual, 100 - 3 * 2)

    def test_parado_gasta_consumo_parado_depois_de_ativado(self):
        s = sim([drone("DR1", "A", velocidade=3)])
        s.atribuir_percurso("DR1", ["A", "B"])     # 1 passo a mover
        s.passo()
        s.passo()                                  # 1 passo parado em B
        self.assertEqual(s.drones["DR1"].energia_atual, 100 - 6 - 0.5)
        self.assertEqual(s.drones["DR1"].passos_movimento, 1)
        self.assertEqual(s.drones["DR1"].passos_parado, 1)

    def test_drone_nunca_ativado_nao_gasta_nem_custa(self):
        s = sim([drone("DR1", "A")], [intruso("IN1", "D")], duracao=5)
        s.executar()
        self.assertEqual(s.drones["DR1"].energia_atual, 100)
        r = s.resultados()
        self.assertEqual(r["custo_total"], 0)
        self.assertEqual(r["drones_usados"], 0)
        self.assertEqual(r["drones"]["DR1"]["energia_consumida"], 0)
        self.assertFalse(any(r["drones"]["DR1"]["custos"].values()))

    def test_sem_energia_para_a_aresta_fica_parado(self):
        s = sim([drone("DR1", "A")])
        s.drones["DR1"].energia_atual = 5          # A-B precisa de 6
        s.atribuir_percurso("DR1", ["A", "B"])
        s.passo()
        self.assertEqual(s.drones["DR1"].estado, "sem_energia")
        self.assertEqual(s.drones["DR1"].posicao, "A")
        self.assertEqual(s.resultados()["falhas_energia"], 1)

    def test_drone_sem_energia_nao_captura(self):
        s = sim([drone("DR1", "B")], [intruso("IN1", "A")])
        s.drones["DR1"].estado = "sem_energia"
        s.atribuir_percurso("IN1", ["A", "B", "C"])
        s.executar(max_passos=6)
        self.assertNotEqual(s.intrusos["IN1"].estado, "capturado")

    def test_custo_operacional(self):
        s = sim([drone("DR1", "A", velocidade=3)])
        s.atribuir_percurso("DR1", ["A", "B"])
        s.passo()                                  # 1 passo em movimento
        s.passo()                                  # 1 passo parado
        # 5 (ativação) + 2*1 (voo) + 0.5*1 (parado) + 1*0 (recargas)
        self.assertEqual(s.resultados()["custo_total"], 7.5)
        d = s.resultados()["drones"]["DR1"]
        self.assertEqual(d["custos"], {"ativacao": 5, "voo": 2, "parado": 0.5, "recarga": 0})
        self.assertEqual(d["energia_consumida"], 6.5)

    def test_consumo_limitado_a_bateria_restante(self):
        d = drone("DR1", "A")
        d.foi_ativado = True
        d.energia_atual = 0.25
        s = sim([d])
        s.passo()
        self.assertEqual(s.resultados()["drones"]["DR1"]["energia_consumida"], 0.25)
        

class TestSementes(unittest.TestCase):
    CENARIO = os.path.join(RAIZ, "cenarios_antigos", "02_dinamico.json")

    def entradas(self, semente):
        s = Simulacao.carregar(self.CENARIO, semente=semente)
        return {i.id: (i.posicao, i.tempo_entrada) for i in s.intrusos.values()}

    def test_sem_semente_fica_como_no_json(self):
        self.assertEqual(self.entradas(None), {"IN1": ("A1", 0), "IN2": ("F6", 0)})

    def test_mesma_semente_da_a_mesma_situacao_e_o_mesmo_resultado(self):
        self.assertEqual(self.entradas(7), self.entradas(7))
        r1 = Simulacao.carregar(self.CENARIO, semente=7)
        r2 = Simulacao.carregar(self.CENARIO, semente=7)
        r1.executar()
        r2.executar()
        self.assertEqual(r1.registo, r2.registo)

    def test_sementes_diferentes_dao_situacoes_diferentes(self):
        situacoes = {tuple(sorted(self.entradas(s).items())) for s in range(1, 11)}
        self.assertGreater(len(situacoes), 1)

    def test_intrusos_entram_longe_dos_drones_e_fora_dos_bens(self):
        s = Simulacao.carregar(self.CENARIO, semente=3)
        bens = {b["local"] for b in s.ambiente.bens.values()}
        for intruso in s.intrusos.values():
            self.assertNotIn(intruso.posicao, bens)
            for d in s.drones.values():
                perto = saltos_ate(s.ambiente, d.posicao, 2)
                self.assertNotIn(intruso.posicao, perto)
            self.assertLessEqual(intruso.tempo_entrada, 5)



class TestRepetibilidade(unittest.TestCase):
    def test_duas_execucoes_iguais_dao_o_mesmo_registo(self):
        def correr():
            s = sim([drone("DR1", "A", 2), drone("DR2", "D", 1)], [intruso("IN1", "B")])
            s.atribuir_percurso("DR1", ["A", "B", "C"])
            s.atribuir_percurso("DR2", ["D", "C", "B"])
            s.executar(ate_percursos_acabarem=True)
            return s.registo
        self.assertEqual(correr(), correr())


class TestCenarios(unittest.TestCase):
    def test_carregar_cenarios_json(self):
        for nome, n_drones, n_intrusos in [("01_basico.json", 1, 1), ("02_dinamico.json", 3, 2)]:
            s = Simulacao.carregar(os.path.join(RAIZ, "cenarios_antigos", nome))
            self.assertEqual(len(s.drones), n_drones)
            self.assertEqual(len(s.intrusos), n_intrusos)
            self.assertGreater(s.duracao_maxima, 0)

    def test_importar_nao_executa_nada(self):
        # Garante que o módulo não tem código solto (o protótipo antigo corria ao importar)
        import importlib
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            import simulacao
            importlib.reload(simulacao)
        self.assertEqual(buf.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
