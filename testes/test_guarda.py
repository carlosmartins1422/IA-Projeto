"""Comportamento do guarda durante a patrulha e depois de outras tarefas."""
from pathlib import Path
import sys
import unittest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from configuracao import criar, ALGORITMOS
from coordenacao import saltos_ate


class TestGuarda(unittest.TestCase):
    def setUp(self):
        self.caminho = RAIZ / "cenarios_antigos" / "10_guarda.json"
        self.s = criar(self.caminho, "cooperativa", "astar", "referencia")
        self.d = self.s.drones["DR1"]
        self.a = self.s.ambiente

    def test_patrulha_sem_sair_do_raio(self):
        for alg in ALGORITMOS:
            with self.subTest(algoritmo=alg):
                s = criar(self.caminho, "direta", alg, "referencia")
                s.intrusos.clear()
                d = s.drones["DR1"]
                zona = set(saltos_ate(s.ambiente, "B2", 1))
                visitados = set()
                for _ in range(12):
                    s.passo()
                    visitados.add(d.posicao)
                    self.assertTrue(zona.issuperset(s.percursos[d.id]))
                self.assertEqual(visitados, zona)

    def test_prioriza_nunca_observado_e_depois_mais_antigo(self):
        self.s.ultima_observacao = dict.fromkeys(self.a.grafo, 5)
        self.s.ultima_observacao["B3"] = None
        self.s.ultima_observacao["C2"] = 0
        self.s._planear_guarda(self.d)
        self.assertEqual(self.d.destino_patrulha, "B3")
        self.s.ultima_observacao["B3"] = 6
        self.s.percursos[self.d.id] = []
        self.s._planear_guarda(self.d)
        self.assertEqual(self.d.destino_patrulha, "C2")

    def test_raio_zero_volta_ao_bem_e_vigia(self):
        self.d.raio_patrulha = 0
        self.d.posicao = "A2"
        self.s.passo()
        self.s.passo()
        self.assertEqual(self.d.posicao, "B2")
        self.assertEqual(self.d.tarefa, "vigia BEM1")
        self.assertEqual(self.d.passos_movimento, 1)

    def test_fecho_de_porta_invalida_destino(self):
        self.s._planear_guarda(self.d)
        destino = self.d.destino_patrulha
        self.a.adicionar_porta("B2", destino, False)
        self.s.passo()
        self.assertNotEqual(destino, self.d.destino_patrulha)
        self.assertNotIn(destino, self.s.percursos[self.d.id])

    def test_retoma_guarda_do_bem_largado_depois_da_perseguicao(self):
        self.s.executar(max_passos=10)
        self.assertEqual(self.d.alvo, "IN1")
        self.assertIsNone(self.d.destino_patrulha)
        self.s.executar(max_passos=4)
        self.assertEqual(self.s.intrusos["IN1"].estado, "capturado")
        self.assertTrue(self.a.bens["BEM1"]["disponivel"])
        self.assertEqual(self.d.bem_atribuido, "BEM1")
        self.assertEqual(self.d.posicao, "B2")

    def test_muda_de_bem_se_o_primeiro_continua_indisponivel(self):
        self.a.recolher_bem("BEM1", "B2")
        self.s.passo()
        self.assertEqual(self.d.bem_atribuido, "BEM2")

    def test_sem_bens_explora_apenas_nos_acessiveis(self):
        self.a.adicionar_local("isolado")
        for bem in self.a.bens.values():
            bem["disponivel"] = False
        self.s.passo()
        self.assertIsNone(self.d.bem_atribuido)
        self.assertTrue(self.d.tarefa.startswith("explora"))
        self.assertNotIn("isolado", self.s.percursos[self.d.id])
        self.assertEqual(self.d.perfil, "guarda")

    def test_recarga_tem_prioridade_e_patrulha_retoma(self):
        self.s.intrusos.clear()
        self.d.energia_atual = 10
        self.s.passo()
        self.assertEqual(self.d.estado, "a_regressar")
        self.assertIsNone(self.d.destino_patrulha)
        for _ in range(15):
            self.s.passo()
        self.assertEqual(self.d.numero_recargas, 1)
        self.assertTrue(self.d.tarefa.startswith("guarda BEM1"))
