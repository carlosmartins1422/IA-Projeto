import os
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from agentes import Drone, Intruso
from ambiente import Ambiente
from coordenacao import CoordenacaoCooperativa
from procura import rota_recarga
from simulacao import AZUL_CLARO, Simulacao


def drone(nome="DR1", local="B", energia=15):
    return Drone(nome, local, 2, energia, 100, 2, 0.5, 10, 5, 2, 0.5, 1)


def mapa():
    a = Ambiente()
    a.adicionar_ligacao("A", "B", 2)
    a.adicionar_ligacao("B", "C", 2)
    a.adicionar_ligacao("C", "D", 2)
    a.adicionar_estacao("R1", "A")
    return a


class TestRecarga(unittest.TestCase):
    def test_prefere_menos_energia_a_menos_tempo(self):
        a = mapa()
        a.adicionar_ligacao("C", "E", 5)
        a.adicionar_estacao("R2", "E")
        # A velocidade 5, E fica a um passo e A a dois, mas A custa menos energia.
        self.assertEqual(rota_recarga(a, "C", 2, a.estacoes), (8, "R1", ["C", "B", "A"]))

    def test_antecipa_regresso_e_so_carrega_depois_de_chegar(self):
        d = drone()
        s = Simulacao(mapa(), [d], [], perseguicao=False)
        s.atribuir_percurso(d.id, ["B", "C"])
        s.passo()  # B-C custaria 4, regresso 8 e margem 10
        self.assertEqual((d.posicao, d.energia_atual, d.estado), ("A", 11, "a_carregar"))
        self.assertEqual(s.ambiente.estacoes["R1"]["drone_a_carregar"], d.id)
        s.passo()
        self.assertEqual(d.energia_atual, 21)
        resumo = s.resultados()["drones"][d.id]
        self.assertEqual(resumo["energia_consumida"], 4)
        self.assertEqual(resumo["custos"], {"ativacao": 5, "voo": 2, "parado": 0.5, "recarga": 1})
        self.assertEqual(resumo["custo"], 8.5)
        for _ in range(8):
            s.passo()
        self.assertEqual((d.energia_atual, d.estado, d.numero_recargas), (100, "disponivel", 1))
        self.assertIsNone(s.ambiente.estacoes["R1"]["drone_a_carregar"])
        self.assertIsNone(d.estacao_reservada)
        self.assertEqual(s.resultados()["custo_total"], 5 + 2 + 9 * 0.5 + 1)

    def test_margem_exata_permite_avancar(self):
        d = drone(energia=22)
        s = Simulacao(mapa(), [d], [], perseguicao=False)
        s.atribuir_percurso(d.id, ["B", "C"])
        s.passo()
        self.assertEqual(d.posicao, "C")

    def test_margem_configuravel_e_passagem_sem_recarga(self):
        d = drone(local="A", energia=15)
        s = Simulacao(mapa(), [d], [], perseguicao=False, margem_recarga=0.05)
        s.atribuir_percurso(d.id, ["A", "B"])
        s.passo()
        self.assertEqual((d.posicao, d.numero_recargas), ("B", 0))

    def test_disputa_reserva_antes_de_chegar_e_liberta_no_fim(self):
        a = mapa()
        d1, d2 = drone(local="C", energia=18), drone("DR2", "B", 10)
        s = Simulacao(a, [d2, d1], [], perseguicao=False)
        s.atribuir_percurso(d1.id, ["C", "D"])
        s.passo()
        self.assertEqual(d1.estacao_reservada, "R1")
        self.assertIsNone(a.estacoes["R1"]["drone_a_carregar"])
        self.assertEqual(d2.estado, "aguarda_recarga")
        for _ in range(11):
            s.passo()
        self.assertEqual(d1.numero_recargas, 1)
        self.assertEqual(a.estacoes["R1"]["drone_a_carregar"], d2.id)

    def test_porta_fecha_durante_regresso_escolhe_outro_posto(self):
        a = mapa()
        a.adicionar_porta("A", "B", True)
        a.adicionar_ligacao("B", "E", 3)
        a.adicionar_estacao("R2", "E")
        d = drone(local="C", energia=16)
        s = Simulacao(a, [d], [], perseguicao=False)
        s.passo()
        self.assertEqual(d.estacao_reservada, "R1")
        a.alterar_porta("A", "B", False)
        s.passo()
        self.assertEqual(d.estacao_reservada, "R2")
        s.passo()
        self.assertEqual((d.posicao, d.estado), ("E", "a_carregar"))

    def test_indisponibilidade_interrompe_sem_carregar(self):
        a = mapa()
        d = drone(local="A", energia=5)
        s = Simulacao(a, [d], [])
        s.passo()
        a.estacoes["R1"]["disponivel"] = False
        s.passo()
        self.assertEqual(d.energia_atual, 14.5)
        self.assertIsNone(a.estacoes["R1"]["drone_a_carregar"])
        self.assertIsNone(d.estacao_reservada)

    def test_cooperacao_transfere_alvo_no_mesmo_passo(self):
        a = mapa()
        d1, d2 = drone(), drone("DR2", "A", 100)
        i = Intruso("IN1", "C", 1, "recolhedor")
        s = Simulacao(a, [d1, d2], [i], estrategia=CoordenacaoCooperativa())
        s._atualizar_perseguicao()
        self.assertEqual(d1.estado, "a_regressar")
        self.assertEqual(d2.tarefa, "perseguir: IN1")
        s._iniciar_travessias()
        self.assertEqual(s.movimentos[d2.id]["destino"], "B")

    def test_mapa_so_destaca_o_posto_em_carga(self):
        a = Ambiente()
        a.adicionar_ligacao("A1", "A2", 1)
        a.adicionar_estacao("R1", "A1")
        d = drone(local="A1", energia=5)
        s = Simulacao(a, [d], [])
        with redirect_stdout(StringIO()) as saida:
            s.passo(mostrar=True)
        self.assertIn(AZUL_CLARO + "|DR1 |", saida.getvalue())

    def test_evento_interrompe_e_reserva_alternativa(self):
        a = mapa()
        a.adicionar_estacao("R2", "C")
        d = drone(local="A", energia=5)
        s = Simulacao(a, [d], [], eventos=[
            {"tempo": 1, "tipo": "recarga", "estacao": "R1", "disponivel": False}
        ])
        s.passo()
        self.assertEqual(d.energia_atual, 15)  # carga de 0 até 1, antes da falha
        self.assertIsNone(a.estacoes["R1"]["drone_a_carregar"])
        self.assertEqual((d.estado, d.estacao_reservada), ("a_regressar", "R2"))
        self.assertEqual(s.percursos[d.id], ["B", "C"])
        self.assertIn((1, "DR1 interrompeu a recarga em R1"), s.registo)

    def test_espera_e_reabertura(self):
        d = drone(local="A", energia=5)
        s = Simulacao(mapa(), [d], [], eventos=[
            {"tempo": 1, "tipo": "recarga", "estacao": "R1", "disponivel": False},
            {"tempo": 2, "tipo": "recarga", "estacao": "R1", "disponivel": True}
        ])
        s.passo()
        self.assertEqual(d.estado, "aguarda_recarga")
        self.assertIsNone(d.estacao_reservada)
        s.passo()
        self.assertEqual(d.energia_atual, 14.5)
        self.assertTrue(s.ambiente.estacoes["R1"]["disponivel"])
        self.assertEqual(s.alteracoes_do_passo, [(True, "Estação R1 voltou a estar disponível")])

    def test_cenario_recargas_travessia_e_retomada(self):
        caminho = os.path.join(os.path.dirname(__file__), "..", "cenarios_antigos", "09_recargas.json")
        s = Simulacao.carregar(caminho)
        s.executar(max_passos=4)
        d = s.drones["DR1"]
        self.assertEqual(s.movimentos[d.id]["destino"], "C2")
        self.assertEqual(s.percursos[d.id], ["C2"])
        self.assertIsNone(d.estacao_reservada)
        self.assertEqual(d.energia_atual, 18)
        s.passo()
        self.assertEqual((d.posicao, d.estado), ("C2", "aguarda_recarga"))
        for _ in range(3):
            s.passo()
        self.assertEqual((d.posicao, d.estado, d.estacao_reservada), ("B2", "a_carregar", "R1"))
        self.assertEqual(s.drones["DR2"].estado, "a_carregar")

    def test_avaria_no_tempo_zero_e_evento_repetido(self):
        a = Ambiente()
        a.adicionar_ligacao("A1", "A2", 1)
        a.adicionar_estacao("R1", "A1")
        evento = {"tempo": 0, "tipo": "recarga", "estacao": "R1", "disponivel": False}
        s = Simulacao(a, [], [], eventos=[evento, evento])
        with redirect_stdout(StringIO()) as saida:
            s.executar(max_passos=0, mostrar=True)
        self.assertIn("\033[31m R  ", saida.getvalue())
        self.assertEqual(len(s.alteracoes_do_passo), 1)
        self.assertIn("sem efeito", s.registo[-1][1])

    def test_evento_recarga_invalido(self):
        for posto, valor in [("R0", True), ("R1", "false")]:
            evento = {"tempo": 0, "tipo": "recarga", "estacao": posto, "disponivel": valor}
            with self.assertRaises(ValueError):
                Simulacao(mapa(), [], [], eventos=[evento]).executar(max_passos=0)

    def test_sobrevoo_no_regresso_e_na_previsao_da_bateria(self):
        a = mapa()
        a.adicionar_barreira("A", "B", True)
        a.adicionar_barreira("B", "C", True)
        d = drone(energia=15)
        s = Simulacao(a, [d], [], perseguicao=False)
        s.atribuir_percurso(d.id, ["B", "C"])
        self.assertTrue(s._precisa_recarga(d))
        s.passo()
        self.assertEqual((d.posicao, d.energia_atual, d.estado), ("A", 11, "a_carregar"))
        a.adicionar_porta("A", "B", False)
        self.assertIsNone(rota_recarga(a, "B", 2, ["R1"]))
