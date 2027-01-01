import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agentes import Intruso
from ambiente import Ambiente
from simulacao import Simulacao


class PerfisIntrusos(unittest.TestCase):
    def setUp(self):
        # B é mais perto de A, mas C fica no caminho para a saída.
        self.mapa = Ambiente()
        self.mapa.adicionar_ligacao("A", "B", 1)
        self.mapa.adicionar_ligacao("A", "C", 3)
        self.mapa.adicionar_ligacao("C", "S", 1)
        self.mapa.adicionar_saida("S")
        self.mapa.adicionar_bem("perto", "B", 10)
        self.mapa.adicionar_bem("longe", "C", 15)

    def iniciar(self, perfil, velocidade=1):
        self.intruso = Intruso("IN1", "A", velocidade, perfil)
        self.sim = Simulacao(self.mapa, [], [self.intruso], perseguicao=False)
        self.sim.executar(max_passos=0)

    def test_ganancioso_ignora_bens_de_passagem_e_respeita_limite(self):
        self.mapa.adicionar_bem("baixo", "A", 1)
        self.mapa.adicionar_bem("alto", "S", 20)
        self.iniciar("ganancioso")
        self.sim.executar()
        self.assertEqual(self.intruso.bens_recolhidos, ["alto", "longe", "perto"])
        self.assertEqual(self.intruso.estado, "fugido")

    def test_ganancioso_desempata_pelo_tempo(self):
        self.mapa.bens["perto"]["valor"] = 15
        self.iniciar("ganancioso")
        self.assertEqual(self.intruso.bem_alvo, "perto")

    def test_apressado_minimiza_tempo_total_mesmo_com_menor_valor(self):
        self.mapa.bens["longe"]["valor"] = 1
        self.iniciar("apressado", velocidade=2)
        self.sim.executar()
        self.assertEqual(self.intruso.bens_recolhidos, ["longe"])
        self.assertEqual(self.intruso.estado, "fugido")
        self.assertEqual(self.sim.tempo, 3)

    def test_apressado_considera_todas_as_saidas(self):
        self.mapa.adicionar_saida("B")
        self.iniciar("apressado")
        self.assertEqual(self.intruso.bem_alvo, "perto")

    def test_ganancioso_ignora_bem_inacessivel(self):
        self.mapa.adicionar_porta("A", "C", False)
        self.iniciar("ganancioso")
        self.assertEqual(self.intruso.bem_alvo, "perto")

    def test_apressado_sem_fuga_espera(self):
        self.mapa.adicionar_porta("C", "S", False)
        self.iniciar("apressado")
        self.assertIsNone(self.intruso.bem_alvo)
        self.assertFalse(self.sim.percursos["IN1"])

    def test_replaneia_se_outro_intruso_recolher_o_alvo(self):
        self.iniciar("ganancioso")
        self.mapa.recolher_bem("longe", "C")
        self.sim.passo()
        self.assertEqual(self.intruso.bens_recolhidos, ["perto"])
