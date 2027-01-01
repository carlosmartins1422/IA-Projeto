"""Circuitos com e sem grelha e interrupções da ronda."""
from pathlib import Path
import sys
import unittest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from ambiente import Ambiente
from configuracao import criar
from patrulha import circuito_perimetral


class TestPerimetral(unittest.TestCase):
    def setUp(self):
        self.s = criar(RAIZ / "cenarios_antigos/11_perimetral.json", "cooperativa", "astar", "referencia")
        self.d = self.s.drones["DR1"]

    def test_sentido_e_desvio_com_porta(self):
        posicoes = [self.d.posicao]
        for _ in range(21):
            self.s.passo()
            posicoes.append(self.d.posicao)
        self.assertEqual(posicoes[:9], "A1 A2 A3 B3 C3 C2 C1 B1 A1".split())
        self.assertEqual(posicoes[10:14], ["A3", "A4", "B4", "B3"])
        self.assertEqual(posicoes[20:], ["A3", "B3"])
        self.assertNotIn("B2", posicoes)

    def test_ciclo_fora_do_bem_nao_serve(self):
        a = Ambiente()
        for u, v in [("N", "E"), ("E", "S"), ("S", "O"), ("O", "N"), ("O", "Bem")]:
            a.adicionar_ligacao(u, v)
        pontos = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "O": (-1, 0), "Bem": (-2, 0)}
        a.definir_coordenadas(pontos)
        self.assertFalse(circuito_perimetral(a, "Bem", set(pontos)))
        a.definir_coordenadas(dict(pontos, Bem=(0, 0)))
        self.assertEqual(set(circuito_perimetral(a, "Bem", set(pontos))), {"N", "E", "S", "O"})

    def test_sem_circuito_faz_cobertura_e_retoma_quando_abre(self):
        self.d.raio_patrulha = 2
        self.s.ambiente.alterar_porta("A3", "B3", False)
        self.s.passo()
        self.assertFalse(self.d.circuito)
        self.assertTrue(self.d.tarefa.startswith("guarda"))
        self.s.ambiente.alterar_porta("A3", "B3", True)
        self.s.passo()
        self.assertEqual(len(self.d.circuito), 8)
        self.assertTrue(self.d.tarefa.startswith("ronda"))

    def test_persegue_e_retoma_a_ronda_do_bem_largado(self):
        self.s.executar(max_passos=23)
        self.assertEqual(self.d.alvo, "IN1")
        self.s.executar(max_passos=4)
        self.assertTrue(self.s.ambiente.bens["BEM1"]["disponivel"])
        self.assertEqual(self.d.bem_atribuido, "BEM1")
        self.assertNotIn("B2", self.d.circuito)
        self.assertIn(self.d.posicao, self.d.circuito)
        self.assertTrue(self.d.tarefa.startswith("ronda BEM1"))

    def test_muda_de_circuito_se_o_bem_continua_indisponivel(self):
        self.s.ambiente.recolher_bem("BEM1", "B2")
        self.s.passo()
        self.assertEqual(self.d.bem_atribuido, "BEM2")
        self.assertNotIn("B4", self.d.circuito)
        self.assertTrue(self.d.tarefa.startswith("ronda BEM2"))

    def test_recarga_e_reentrada_pelo_no_mais_proximo(self):
        self.s.eventos.clear()
        self.d.posicao = "A5"
        self.d.energia_atual = 10
        self.s.passo()
        self.assertEqual(self.d.estado, "a_regressar")
        for _ in range(13):
            self.s.passo()
        self.assertEqual(self.d.numero_recargas, 1)
        self.assertEqual((self.d.posicao, self.d.energia_atual), ("A1", 100))
        self.s.passo()
        self.assertEqual(self.d.posicao, "A2")
        self.assertTrue(self.d.tarefa.startswith("ronda"))

    def test_reentrada_fora_da_zona(self):
        self.d.posicao = "B5"
        self.s.passo()
        self.assertEqual(self.d.destino_patrulha, "B3")
        self.s.passo()
        self.assertEqual(self.d.posicao, "B3")
        self.s.passo()
        self.assertEqual(self.d.posicao, "C3")
