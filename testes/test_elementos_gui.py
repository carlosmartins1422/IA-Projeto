"""Regras do mapa personalizado, sem abrir o Tkinter."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from agentes import Drone
from gui.agentes_gui import novo_drone, novo_intruso
from gui.elementos_gui import Elementos
from gui.missao_gui import previsualizar_mapa, cenario_personalizado, Missao, presentes


class TestElementos(unittest.TestCase):
    def setUp(self):
        self.e = Elementos()
        self.drones = [dict(novo_drone(i), perfil=p, posicao="A1")
                       for i, p in enumerate(("guarda", "perimetral", "sentinela", "explorador"))]

    def test_missao_personalizada_nos_tres_mapas(self):
        for mapa in ("Médio", "Grande", "Livre"):
            with self.subTest(mapa=mapa):
                a = previsualizar_mapa(mapa).ambiente
                inicio, alvo, saida, posto = list(a.grafo)[:4]
                elementos = Elementos()
                elementos.colocar("Bem", alvo, 75)
                elementos.colocar("Saída", saida)
                elementos.colocar("Recarga", posto)
                elementos.atribuicoes["DR1"] = "BEM1"
                drone = dict(novo_drone(0), posicao=inicio, perfil="guarda")
                intruso = dict(novo_intruso(0), posicao=posto, tempo_entrada=3)
                dados = cenario_personalizado(mapa, [drone], [intruso], elementos)
                m = Missao(dados, "cooperativa", "astar", "referencia")
                self.assertEqual(m.sim.ambiente.grafo, a.grafo)
                self.assertEqual(m.sim.ambiente.coordenadas, a.coordenadas)
                self.assertEqual(m.sim.ambiente.portas, a.portas)
                self.assertEqual(m.sim.ambiente.barreiras, a.barreiras)
                self.assertFalse(m.sim.eventos)
                self.assertNotIn("IN1", presentes(m.sim))
                self.assertEqual(m.sim.drones["DR1"].bem_atribuido, "BEM1")
                self.assertEqual(m.sim.duracao_maxima, 103)
                for _ in range(3):
                    self.assertTrue(m.avancar())
                m.recuar()
                self.assertEqual(m.sim.tempo, 2)
                while m.avancar():
                    pass
                self.assertTrue(m.sim.terminou())

    def test_reiniciar_preserva_dados_iniciais(self):
        self.e.colocar("Bem", "B2", 75)
        self.e.colocar("Saída", "C3")
        intruso = dict(novo_intruso(0), posicao="A3", tempo_entrada=105)
        dados = cenario_personalizado("Médio", self.drones[2:], [intruso], self.e)
        m = Missao(dados, "direta", "bfs", "referencia")
        m.sim.ambiente.bens["BEM1"]["disponivel"] = False
        intruso["posicao"] = "C3"
        self.e.colocar("Bem", "B2", 40)
        self.drones[2]["energia_atual"] = 1
        outra = Missao(dados, "barreiras", "ucs", "referencia").sim
        self.assertTrue(outra.ambiente.bens["BEM1"]["disponivel"])
        self.assertEqual(outra.ambiente.bens["BEM1"]["valor"], 75)
        self.assertEqual(outra.intrusos["IN1"].posicao, "A3")
        self.assertEqual(outra.drones["DR3"].energia_atual, 100)
        self.assertGreater(outra.duracao_maxima, 105)

    def test_minimos_sem_recarga(self):
        with self.assertRaises(ValueError):
            self.e.validar([])
        self.e.colocar("Bem", "A1")
        with self.assertRaises(ValueError):
            self.e.validar([])
        self.e.colocar("Saída", "A2")
        self.assertEqual(self.e.validar([]), [])

    def test_atribuicao_partilhada_e_remocao(self):
        self.e.colocar("Bem", "A1")
        self.e.colocar("Saída", "A2")
        self.e.atribuicoes = {"DR1":"BEM1", "DR2":"BEM1", "DR3":"BEM1"}
        agentes = [Drone(**d) for d in self.e.validar(self.drones)]
        self.assertEqual([d.bem_atribuido for d in agentes], ["BEM1","BEM1",None,None])
        self.e.colocar("Remover", "A1")
        self.e.colocar("Bem", "B1")
        self.assertFalse(self.e.atribuicoes)
        with self.assertRaisesRegex(ValueError, "DR1"):
            self.e.validar(self.drones)

    def test_elementos_e_atualizacao(self):
        a = previsualizar_mapa("Médio").ambiente
        self.e.colocar("Bem", "A1")
        self.e.colocar("Bem", "A1", "37,5")
        self.e.colocar("Saída", "B3")
        self.e.colocar("Recarga", "C4")
        self.e.aplicar(a)
        self.assertEqual(a.bens["BEM1"]["valor"], 37.5)
        self.assertEqual(a.saidas, {"B3"})
        self.assertEqual(a.estacoes["R1"]["local"], "C4")
        with self.assertRaises(ValueError):
            self.e.colocar("Saída", "C4")
        for no in ("C4", "B3"):
            self.e.colocar("Remover", no)
        self.e.aplicar(a)
        self.assertFalse(a.estacoes or a.saidas)

    def test_valores_invalidos(self):
        for valor in ("", "abc", -1, "inf", "nan"):
            with self.subTest(valor=valor), self.assertRaises(ValueError):
                self.e.colocar("Bem", "A1", valor)
        self.assertFalse(self.e.bens)
