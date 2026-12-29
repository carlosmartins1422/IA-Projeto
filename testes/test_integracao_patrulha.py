"""Transições entre patrulha, perseguição, interceção e recarga."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from agentes import Drone, Intruso, PERFIS_DRONES
from ambiente import Ambiente
from coordenacao import CoordenacaoCooperativa
from simulacao import Simulacao


def drone(ident, local, perfil, energia=100):
    bem = "BEM1" if perfil in ("guarda", "perimetral") else None
    return Drone(ident, local, 1, energia, 100, 2, 0.5, 10, 5, 2, 0.5, 1,
                 alcance_deteccao=3, perfil=perfil, bem_atribuido=bem)


class TestIntegracaoPatrulha(unittest.TestCase):
    def setUp(self):
        self.a = Ambiente()
        for u, v in [("A", "B"), ("B", "C"), ("C", "D"), ("D", "S")]:
            self.a.adicionar_ligacao(u, v)
        self.a.adicionar_saida("S")
        self.a.adicionar_bem("BEM1", "A", 10)
        self.i = Intruso("IN1", "C", 1, "recolhedor")

    def simular(self, *drones):
        return Simulacao(self.a, drones, [self.i], estrategia=CoordenacaoCooperativa())

    def test_intercecao_interrompe_todos_os_perfis_e_liberta_o_alvo(self):
        for perfil in PERFIS_DRONES:
            with self.subTest(perfil=perfil):
                self.i = Intruso("IN1", "C", 1, "recolhedor")
                perseguidor = drone("DR1", "B", "sentinela")
                d = drone("DR2", "D", perfil)
                d.destino_patrulha = "B"
                s = self.simular(perseguidor, d)
                s._atualizar_perseguicao()
                self.assertEqual(d.tarefa, "intercetar: IN1")
                self.assertIsNone(d.destino_patrulha)
                self.assertEqual(s.percursos[d.id], ["S"])
                self.i.estado = "capturado"
                s._atualizar_perseguicao()
                self.assertIsNone(d.alvo)
                self.assertNotIn(d.id, s.estrategia.planos)
                self.assertNotEqual(d.tarefa, "intercetar: IN1")
                self.assertEqual(d.perfil, perfil)

    def test_espera_sem_rota_antiga_e_recarrega_ao_reabrir(self):
        self.a.adicionar_estacao("R", "B")
        self.a.estacoes["R"]["disponivel"] = False
        d = drone("DR1", "B", "explorador", energia=50)
        s = self.simular(d)
        s._atualizar_perseguicao()
        self.assertEqual(d.estado, "aguarda_recarga")
        self.assertIsNone(d.alvo)
        self.assertIsNone(d.destino_patrulha)
        self.assertFalse(s.percursos[d.id])
        self.assertNotIn(d.id, s.estrategia.planos)
        self.a.estacoes["R"]["disponivel"] = True
        s.passo()
        self.assertEqual(d.estado, "a_carregar")
        self.assertEqual(d.energia_atual, 60)

    def test_recarga_retira_plano_do_ultimo_intercetor(self):
        self.a.adicionar_estacao("R", "D")
        p = drone("DR1", "B", "explorador")
        d = drone("DR2", "D", "guarda", energia=10)
        s = self.simular(p, d)
        s._atualizar_perseguicao()
        self.assertEqual(d.estado, "a_carregar")
        self.assertNotIn(d.id, s.estrategia.planos)
        self.assertEqual(p.alvo, "IN1")

    def test_falta_de_energia_limpa_destino(self):
        d = drone("DR1", "A", "guarda", energia=1)
        s = self.simular(d)
        s.intrusos.clear()
        s.passo()
        self.assertEqual(d.estado, "sem_energia")
        self.assertIsNone(d.destino_patrulha)
        self.assertFalse(s.percursos[d.id])
