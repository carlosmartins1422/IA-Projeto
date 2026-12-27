# TESTES DAS EXPERIÊNCIAS (Fase 5)
# Correr a partir da pasta do projeto:   python3 -m unittest discover -s testes -v

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from experiencias import (
    CENARIOS, SEMENTES, HIPOTESES, simulacoes_h2, ic95_diferencas, resumo,
    avaliar_h1, avaliar_h2, avaliar_h3, conclusao_h1, conclusao_h2, conclusao_h3
)


from simulacao import Simulacao
from coordenacao import saltos_ate


class TestEntradas(unittest.TestCase):
    def test_h2_mesmas_entradas_nas_quatro_configuracoes(self):
        sorteios = set()
        for semente in SEMENTES:
            simulacoes = simulacoes_h2(semente)
            self.assertEqual(set(simulacoes), {1, 2, 3, 4})
            entradas = set()
            for sim in simulacoes.values():
                entradas.add(tuple((i.id, i.posicao, i.tempo_entrada) for i in sim.intrusos.values()))
                locais = {i.posicao for i in sim.intrusos.values()}
                self.assertEqual(len(locais), len(sim.intrusos))
                self.assertTrue(locais.isdisjoint(sim.ambiente.saidas))
                self.assertTrue(locais.isdisjoint(b["local"] for b in sim.ambiente.bens.values()))
                for d in sim.drones.values():
                    self.assertTrue(locais.isdisjoint(saltos_ate(sim.ambiente, d.posicao, 2)))
            self.assertEqual(len(entradas), 1)
            sorteios.update(entradas)
        self.assertGreater(len(sorteios), 1)

    def test_sorteio_exclui_saidas_em_todos_os_cenarios(self):
        for caminho in CENARIOS.rglob("*.json"):
            sim = Simulacao.carregar(caminho, semente=1)
            self.assertTrue(sim.entradas_validas().isdisjoint(sim.ambiente.saidas))
            for i in sim.intrusos.values():
                self.assertNotIn(i.posicao, sim.ambiente.saidas)

    def test_basico_sem_locais_a_tres_saltos_mantem_entrada(self):
        sim = Simulacao.carregar(CENARIOS / "01_basico.json", semente=3)
        self.assertEqual(sim.intrusos["IN1"].posicao, "Entrada")


class TestEstatistica(unittest.TestCase):
    def test_ic_vazio_e_singular(self):
        r = ic95_diferencas([])
        self.assertEqual(r["n"], 0)
        self.assertIsNone(r["media"])
        r = ic95_diferencas([2.0])
        self.assertEqual(r["n"], 1)
        self.assertIsNone(r["ic_inf"])

    def test_ic_nunca_contem_zero_quando_todas_as_diferencas_positivas(self):
        r = ic95_diferencas([1.0] * 10)
        self.assertAlmostEqual(r["media"], 1.0)
        self.assertAlmostEqual(r["ic_inf"], 1.0)
        self.assertAlmostEqual(r["ic_sup"], 1.0)

    def test_resumo_ignora_none(self):
        self.assertAlmostEqual(resumo([1.0, None, 3.0]), 2.0)
        self.assertIsNone(resumo([None]))


def _linhas_h1(taxa_dif=0.2, custo_coop=10.0):
    linhas = []
    h1 = next(h for h in HIPOTESES if h.id == "H1")
    for cenario in h1.cenarios:
        for s in SEMENTES:
            linhas.append({
                "cenario": cenario, "semente": s, "estrategia": "direta",
                "taxa_captura": 0.5, "custo_total": 10.0,
                "tempo_captura_medio": 5.0,
            })
            linhas.append({
                "cenario": cenario, "semente": s, "estrategia": "cooperativa",
                "taxa_captura": 0.5 + taxa_dif, "custo_total": custo_coop,
                "tempo_captura_medio": 5.0,
            })
    return linhas


class TestConclusoes(unittest.TestCase):
    def test_h1_aumento_captura_reducao_custo(self):
        texto = conclusao_h1(avaliar_h1(_linhas_h1(0.20, 8)))
        self.assertIn("CONFIRMADA", texto)
        self.assertIn("aumentou 20,0 pontos percentuais", texto)
        self.assertIn("diminuiu 20,0%", texto)

    def test_h1_reducao_captura_aumento_custo(self):
        texto = conclusao_h1(avaliar_h1(_linhas_h1(-0.15, 12)))
        self.assertIn("REFUTADA", texto)
        self.assertIn("diminuiu 15,0 pontos percentuais", texto)
        self.assertIn("aumentou 20,0%", texto)
        self.assertIn("limite de custo", texto)

    def test_h1_inconclusiva_sem_diferenca_media(self):
        linhas = _linhas_h1(0, 10)
        for linha in linhas:
            if linha["estrategia"] == "cooperativa":
                linha["taxa_captura"] = 0.75 if linha["semente"] % 2 else 0.25
        texto = conclusao_h1(avaliar_h1(linhas))
        self.assertIn("INCONCLUSIVA", texto)
        self.assertIn("inclui zero", texto)
        self.assertIn("manteve-se", texto)

    def test_h2_sem_ganhos_decrescentes(self):
        taxas = {1: 0.25, 2: 0.25, 3: 0.5, 4: 0.75}
        linhas = [{"n_drones": n, "semente": s, "taxa_captura": taxa,
                   "custo_total": 10 - n, "custo_por_captura": 1}
                  for n, taxa in taxas.items() for s in SEMENTES]
        texto = conclusao_h2(avaliar_h2(linhas))
        self.assertIn("REFUTADA", texto)
        self.assertIn("diminuiu 3,0 unidades", texto)
        self.assertIn("ganhos decrescentes e aumento do custo", texto)

    def test_h3_mais_nos_e_custo_nao_otimo(self):
        linhas = [{"heuristica": h, "sucesso": True, "nos_explorados": nos,
                   "custo_do_caminho": custo, "custo_otimo": 10,
                   "excesso_custo": custo - 10, "excesso_relativo": (custo - 10) / 10,
                   "tempo_pesquisa_ms": 1}
                  for h, nos, custo in [("referencia", 10, 10), ("obstaculos", 12, 11),
                                        ("risco", 10, 10)]]
        texto = conclusao_h3(avaliar_h3(linhas))
        self.assertIn("aumentou 20,0%", texto)
        self.assertIn("atingido em 0 de 1", texto)
        self.assertIn("0 de 1 pesquisas excederam", texto)


class TestHipoteses(unittest.TestCase):
    def test_h1_confirmada_quando_ganho_e_custo_cumprem_criterio(self):
        r = avaliar_h1(_linhas_h1(taxa_dif=0.2, custo_coop=10.0))
        self.assertEqual(r["veredicto"], "CONFIRMADA")

    def test_h1_refutada_quando_ganho_abaixo_de_10_pontos(self):
        r = avaliar_h1(_linhas_h1(taxa_dif=0.05, custo_coop=9.0))
        self.assertEqual(r["veredicto"], "REFUTADA")

    def test_h1_refutada_quando_custo_sobe_demais(self):
        r = avaliar_h1(_linhas_h1(taxa_dif=0.2, custo_coop=12.0))
        self.assertEqual(r["veredicto"], "REFUTADA")

    def test_h2_confirmada_com_ganhos_decrescentes_e_custo_crescente(self):
        linhas = []
        taxas = {1: 0.2, 2: 0.5, 3: 0.8, 4: 0.9}
        custos = {1: 10.0, 2: 20.0, 3: 30.0, 4: 40.0}
        for n in (1, 2, 3, 4):
            for s in SEMENTES:
                linhas.append({
                    "n_drones": n, "semente": s, "taxa_captura": taxas[n],
                    "custo_total": custos[n], "custo_por_captura": 1.0,
                })
        r = avaliar_h2(linhas)
        self.assertEqual(r["veredicto"], "CONFIRMADA")

    def test_h3_refutada_se_obstaculos_reduz_menos_de_10_por_cento(self):
        linhas = []
        for h in ("referencia", "obstaculos", "risco"):
            for i in range(10):
                linhas.append({
                    "heuristica": h, "sucesso": True, "nos_explorados": 10,
                    "custo_do_caminho": 10, "custo_otimo": 10,
                    "excesso_custo": 0, "excesso_relativo": 0.0,
                    "tempo_pesquisa_ms": 1.0,
                })
        r = avaliar_h3(linhas)
        self.assertAlmostEqual(r["reducao_nos"], 0.0)
        self.assertFalse(r["cond_obst"])
        self.assertEqual(r["veredicto"], "REFUTADA")


if __name__ == "__main__":
    unittest.main()
