"""Gravação e reabertura de cenários sem escrever na pasta do projeto."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gui import missao_gui as gui
from gui.agentes_gui import novo_drone, novo_intruso
from gui.elementos_gui import Elementos


class TestGuardarCenario(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        destino = patch.object(gui, "CENARIOS", Path(pasta.name) / "cenarios")
        destino.start()
        self.addCleanup(destino.stop)

    def test_reabrir_cada_mapa(self):
        for mapa in gui.MAPAS_CRIACAO:
            with self.subTest(mapa=mapa):
                nos = list(gui.previsualizar_mapa(mapa).ambiente.grafo)
                e = Elementos()
                e.colocar("Bem", nos[0], "37,5")
                e.colocar("Saída", nos[1])
                e.colocar("Recarga", nos[2])
                e.atribuicoes["DR1"] = "BEM1"
                d = dict(novo_drone(0), posicao=nos[0], perfil="guarda")
                i = dict(novo_intruso(0), posicao=nos[3], tempo_entrada=4)
                dados = gui.cenario_personalizado(mapa, [d], [i], e)
                nome = f"Missão {mapa}"
                caminho = gui.guardar_cenario(dados, nome + ".JSON")
                self.assertIn(caminho, gui.cenarios())
                self.assertEqual(gui.nome_cenario(caminho), "Meu · " + nome)
                self.assertEqual(caminho.name, nome + ".json")
                self.assertEqual(dados["id"], "personalizado")
                self.assertEqual(json.loads(caminho.read_text(encoding="utf-8")), dict(dados, id=nome))
                original, guardada = [gui.Missao(f, "cooperativa", "astar", "referencia")
                                      for f in (dados, caminho)]
                while original.avancar():
                    self.assertTrue(guardada.avancar())
                self.assertTrue(guardada.sim.terminou())
                self.assertEqual(original.sim.registo, guardada.sim.registo)

    def test_nome_invalido(self):
        for nome in ("", "  ", ".json", ".", "..", "../01_basico", "a/b", r"a\b", "/tmp/teste"):
            with self.subTest(nome=nome), self.assertRaises(ValueError):
                gui.caminho_personalizado(nome)

    def test_substituicao_explicita(self):
        caminho = gui.guardar_cenario({"valor":1}, "teste")
        with self.assertRaises(FileExistsError):
            gui.guardar_cenario({"valor":2}, "teste.json")
        self.assertEqual(json.loads(caminho.read_text())["valor"], 1)
        gui.guardar_cenario({"valor":2}, "teste", substituir=True)
        with self.assertRaises(ValueError):
            gui.guardar_cenario({"valor":float("inf")}, "teste", substituir=True)
        self.assertEqual(json.loads(caminho.read_text())["valor"], 2)
