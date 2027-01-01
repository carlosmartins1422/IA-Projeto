"""Reservas de destinos e de cobertura durante a patrulha."""
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from agentes import Drone, Intruso
from ambiente import Ambiente
from configuracao import criar
from coordenacao import CoordenacaoCooperativa
from patrulha import ReservasPatrulha, destino_explorador
from simulacao import Simulacao


def drone(ident, local="A", perfil="explorador", bem=None, alcance=0):
    return Drone(ident, local, 1, 100, 100, 2, 0.5, 10, 5, 2, 0.5, 1,
                 alcance_deteccao=alcance, perfil=perfil, bem_atribuido=bem)


class TestPatrulhaCooperativa(unittest.TestCase):
    def setUp(self):
        self.a = Ambiente()
        self.a.adicionar_ligacao("A", "B", 3)
        self.a.adicionar_ligacao("A", "C", 4)
        self.d1 = drone("DR1")
        self.d2 = drone("DR2")

    def simular(self):
        return Simulacao(self.a, [self.d1, self.d2], [], estrategia=CoordenacaoCooperativa())

    def test_demonstracao_quatro_perfis(self):
        s = criar(RAIZ / "cenarios_antigos/14_quatro_perfis.json", "cooperativa", "astar", "referencia")
        s.executar(max_passos=0)
        trajetos = {k: [] for k in s.drones}
        for _ in range(15):
            s.passo()
            for k, drone in s.drones.items():
                trajetos[k].append(drone.posicao)
        self.assertEqual(set(trajetos["DR1"]), {"D5"})
        self.assertEqual(trajetos["DR2"][1:8:2], ["B2"] * 4)
        self.assertEqual(set(trajetos["DR2"][:8:2]), {"A2", "B1", "B3", "C2"})
        self.assertEqual(len(set(trajetos["DR3"][:8])), 8)
        self.assertNotIn("B8", trajetos["DR3"])
        self.assertEqual(trajetos["DR3"][7], "A7")
        self.assertGreater(len(set(trajetos["DR4"])), 8)
        self.assertNotIn(None, s.ultima_observacao.values())

    def test_comparacao_no_mesmo_mapa(self):
        for modo in ("direta", "cooperativa", "barreiras"):
            s = criar(RAIZ / "cenarios_antigos/13_patrulha_cooperativa.json", modo, "astar", "referencia")
            s.executar(max_passos=1)
            destinos = [d.destino_patrulha for d in s.drones.values()]
            self.assertEqual(destinos, ["B3", "B3" if modo == "direta" else "B5"])
            s.passo()
            s.passo()
            vistos = sum(t is not None for t in s.ultima_observacao.values())
            self.assertEqual(vistos, 11 if modo == "direta" else 21)

    def test_cobertura_futura_nao_conta_como_observacao(self):
        s = self.simular()
        s.passo()
        self.assertEqual((self.d1.destino_patrulha, self.d2.destino_patrulha), ("B", "C"))
        self.assertIsNone(s.ultima_observacao["B"])
        self.assertIsNone(s.ultima_observacao["C"])

    def test_em_transito_reserva_ate_chegar(self):
        s = self.simular()
        s.atribuir_percurso("DR2", ["A", "B"])
        self.d2.destino_patrulha = "B"
        s._tentar_iniciar("DR2")
        s.passo()
        self.assertEqual(self.d1.destino_patrulha, "C")

    def test_cobertura_de_outro_drone_e_portas(self):
        self.a.adicionar_ligacao("B", "D")
        self.a.adicionar_porta("B", "D")
        self.d2.alcance_deteccao = 1
        vistos = {"A": 1, "B": 1, "C": 1, "D": None}
        for aberta in (True, False):
            self.a.alterar_porta("B", "D", aberta)
            reservas = ReservasPatrulha()
            reservas.reservar(self.a, self.d2, "B")
            self.assertEqual("D" in reservas.cobertos, aberta)
        reservas = ReservasPatrulha()
        self.a.alterar_porta("B", "D", True)
        reservas.reservar(self.a, self.d2, "B")
        self.assertIsNone(destino_explorador(self.a, self.d1, vistos, 1, reservas))

    def test_posto_fixo_tem_prioridade_sobre_identificador(self):
        self.d2 = drone("DR2", "B", "sentinela", alcance=1)
        self.a.adicionar_ligacao("B", "D")
        s = self.simular()
        s.ultima_observacao.update(A=1, B=1, D=None, C=0)
        s.tempo = 1
        s._atualizar_perseguicao()
        self.assertEqual(self.d1.destino_patrulha, "C")

    def test_guarda_mesmo_bem_destinos_distintos(self):
        self.a.adicionar_bem("BEM1", "A", 10)
        self.d1 = drone("DR1", perfil="guarda", bem="BEM1")
        self.d2 = drone("DR2", perfil="guarda", bem="BEM1")
        s = self.simular()
        s.passo()
        self.assertEqual({self.d1.destino_patrulha, self.d2.destino_patrulha}, {"B", "C"})

    def test_recarga_liberta_destino(self):
        self.a.adicionar_estacao("R", "A")
        self.d1.energia_atual = 10
        s = self.simular()
        s.passo()
        self.assertEqual(self.d1.estado, "a_carregar")
        self.assertEqual(self.d2.destino_patrulha, "B")

    def test_perseguicao_liberta_destino(self):
        s = self.simular()
        s._atualizar_perseguicao()
        self.assertEqual(self.d1.destino_patrulha, "B")
        # O segundo drone volta a decidir depois de terminar o seu percurso.
        s.percursos["DR2"] = []
        self.d2.destino_patrulha = None
        self.d1.alcance_deteccao = 1
        # Com outro intruso ativo fora do alcance não se reforça o único alvo visível.
        self.a.adicionar_ligacao("C", "D", 1)
        s.intrusos["IN2"] = Intruso("IN2", "D", 1, "recolhedor")
        s.intrusos["IN1"] = Intruso("IN1", "C", 1, "recolhedor")
        s._atualizar_perseguicao()
        self.assertEqual(self.d1.alvo, "IN1")
        self.assertIsNone(self.d1.destino_patrulha)
        self.assertEqual(self.d2.destino_patrulha, "B")

    def test_perimetrais_no_mesmo_ponto_escalonam_partidas(self):
        s = criar(RAIZ / "cenarios_antigos/11_perimetral.json", "cooperativa", "astar", "referencia")
        s.drones["DR2"] = drone("DR2", "A1", "perimetral", "BEM1")
        s.passo()
        self.assertEqual(s.drones["DR1"].posicao, "A2")
        self.assertEqual(s.drones["DR2"].posicao, "A1")
        s.passo()
        self.assertEqual(s.drones["DR2"].posicao, "A2")
