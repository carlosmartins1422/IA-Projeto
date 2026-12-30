"""Configuração dos perfis sem alterar as estratégias de perseguição."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from configuracao import criar


class TestPerfisDrones(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.caminho = Path(pasta.name) / "perfis.json"
        self.base = RAIZ / "cenarios_antigos" / "02_dinamico.json"
        self.dados = json.loads(self.base.read_text(encoding="utf-8"))

    def carregar(self, modo="cooperativa"):
        self.caminho.write_text(json.dumps(self.dados), encoding="utf-8")
        return criar(self.caminho, modo, "astar", "referencia")

    def test_cenario_antigo_e_posicao_inicial(self):
        d = self.carregar().drones["DR1"]
        self.assertEqual(d.perfil, "sentinela")
        self.assertIsNone(d.bem_atribuido)
        d.posicao = "B2"
        self.assertEqual(d.posicao_inicial, "A2")

    def test_tres_perfis_e_raio_independente_da_detecao(self):
        d1, d2, d3 = self.dados["drones"]
        d1.update(perfil="sentinela")
        d2.update(perfil="guarda", bem_atribuido="BEM1", alcance_deteccao=4)
        d3.update(perfil="explorador")
        s = self.carregar()
        self.assertEqual([d.perfil for d in s.drones.values()], ["sentinela", "guarda", "explorador"])
        guarda = s.drones["DR2"]
        self.assertEqual(guarda.bem_atribuido, "BEM1")
        self.assertEqual(guarda.raio_patrulha, 2)
        self.assertEqual(guarda.alcance_deteccao, 4)
        for raio in (0, 3):
            d2["raio_patrulha"] = raio
            self.assertEqual(self.carregar().drones["DR2"].raio_patrulha, raio)

    def test_configuracoes_invalidas_identificam_o_drone(self):
        original = self.dados["drones"][0]
        for dados in ({"perfil": "invalido"}, {"perfil": "guarda"},
                      {"perfil": "guarda", "bem_atribuido": "BEM99"},
                      {"perfil": "explorador", "bem_atribuido": "BEM1"}):
            with self.subTest(dados=dados), self.assertRaisesRegex(ValueError, "DR1"):
                self.dados["drones"][0] = {**original, **dados}
                self.carregar()

    def test_raio_invalido(self):
        for raio in (-1, 1.5, True, "2", None):
            with self.subTest(raio=raio), self.assertRaisesRegex(ValueError, "raio_patrulha"):
                self.dados["drones"][0].update(perfil="guarda", bem_atribuido="BEM1", raio_patrulha=raio)
                self.carregar()
