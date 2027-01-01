"""Escolha de destinos e prioridades do explorador."""
from pathlib import Path
import sys
import unittest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from ambiente import Ambiente
from configuracao import criar
from patrulha import destino_explorador, tempos_voo
from simulacao import Simulacao


class TestExplorador(unittest.TestCase):
    def setUp(self):
        self.s = criar(RAIZ / "cenarios_antigos/12_explorador.json", "cooperativa", "astar", "referencia")
        self.d = self.s.drones["DR1"]

    def test_prioriza_nunca_observado_e_depois_mais_antigo(self):
        a = Ambiente()
        a.adicionar_ligacao("A1", "B", 1)
        a.adicionar_ligacao("A1", "C", 10)
        self.d.alcance_deteccao = 0
        vistos = {"A1": 10, "B": 0, "C": None}
        self.assertEqual(destino_explorador(a, self.d, vistos, 10), "C")
        vistos.update(B=1, C=0)
        self.assertEqual(destino_explorador(a, self.d, vistos, 10), "C")
        vistos["B"] = 0
        self.assertEqual(destino_explorador(a, self.d, vistos, 10), "B")

    def test_bem_disponivel_desempata_e_rota_conta_tempo(self):
        a = Ambiente()
        a.adicionar_ligacao("A1", "B", 2)
        a.adicionar_ligacao("A1", "C", 1)
        a.adicionar_bem("BEM", "C", 10)
        vistos = {"A1": 0, "B": None, "C": None}
        self.d.alcance_deteccao = 0
        self.assertEqual(destino_explorador(a, self.d, vistos, 0), "C")
        a.recolher_bem("BEM", "C")
        self.assertEqual(destino_explorador(a, self.d, vistos, 0), "B")
        self.d.velocidade = 1
        self.assertEqual(destino_explorador(a, self.d, vistos, 0), "C")

    def test_explorador_observa_c_a_partir_de_b_mesmo_com_barreira(self):
        a = Ambiente()
        a.adicionar_ligacao("A1", "B")
        a.adicionar_ligacao("B", "C")
        a.adicionar_barreira("B", "C", True)
        vistos = {"A1": 0, "B": 0, "C": None}
        self.assertEqual(destino_explorador(a, self.d, vistos, 0), "B")
        a.alterar_barreira("B", "C", False)
        self.assertEqual(destino_explorador(a, self.d, vistos, 0), "B")

    def test_vigia_se_toda_a_zona_acessivel_estiver_coberta(self):
        self.d.alcance_deteccao = 10
        self.s.passo()
        self.assertIsNone(self.d.destino_patrulha)
        self.assertFalse(self.d.foi_ativado)
        self.assertEqual(self.d.energia_atual, 100)
        self.assertNotIn("B4", tempos_voo(self.s.ambiente.mapa_voo(), "A1", 2))

    def test_replaneia_se_a_porta_fechar_mais_a_frente(self):
        a = Ambiente()
        for u, v in [("A1", "B"), ("B", "C"), ("C", "D")]:
            a.adicionar_ligacao(u, v)
        a.adicionar_porta("C", "D", False)
        s = Simulacao(a, [self.d], [])
        s.atribuir_percurso("DR1", ["A1", "B", "C", "D"])
        self.d.destino_patrulha = "D"
        s.passo()
        self.assertNotIn("D", s.percursos["DR1"])
        self.assertNotEqual(self.d.destino_patrulha, "D")

    def test_persegue_e_retoma_apos_captura(self):
        self.s.executar(max_passos=13)
        self.assertNotIn(None, self.s.ultima_observacao.values())
        self.s.executar(max_passos=10)
        self.assertEqual(self.d.alvo, "IN1")
        self.assertIsNone(self.d.destino_patrulha)
        self.s.executar(max_passos=2)
        self.assertEqual(self.s.intrusos["IN1"].estado, "capturado")
        self.assertIsNone(self.d.alvo)
        self.assertIsNotNone(self.d.destino_patrulha)

    def test_recarga_antes_da_patrulha(self):
        self.d.energia_atual = 10
        self.s.passo()
        self.assertEqual(self.d.estado, "a_carregar")
        self.assertIsNone(self.d.destino_patrulha)
        self.s.executar(max_passos=9)
        self.assertEqual(self.d.estado, "disponivel")
        self.assertTrue(self.d.tarefa.startswith("explora"))
