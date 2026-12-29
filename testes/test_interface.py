"""Verifica o modelo da janela sem precisar de um monitor."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gui.missao_gui import CENARIOS, Missao, criar, disposicao, presentes, info_drone, nivel_cobertura, nome_agente
from procura import registo_gui


class TestInterface(unittest.TestCase):
    def test_nomes_intrusos(self):
        sim = Missao(CENARIOS / "09_recargas.json", "cooperativa", "astar", "referencia").sim
        self.assertEqual(nome_agente(sim.intrusos["IN1"]), "IN1 - Recolhedor")
        self.assertEqual(nome_agente(sim.intrusos["IN2"]), "IN2 - Oportunista")
        sim.intrusos["IN1"].bens_recolhidos.append("BEM1")
        self.assertEqual(nome_agente(sim.intrusos["IN1"]), "IN1 - Recolhedor")

    def test_escala_cobertura(self):
        for ultima, nivel in [(None, "Nunca"), (7, "Agora"), (6, "1–3"),
                              (4, "1–3"), (3, "4–6"),
                              (1, "4–6"), (0, "7+")]:
            self.assertEqual(nivel_cobertura(7, ultima), nivel)

    def test_cobertura_ao_recuar(self):
        m = Missao(CENARIOS / "12_explorador.json", "cooperativa", "astar", "referencia")
        def cobertura(no):
            return nivel_cobertura(m.sim.tempo, m.sim.ultima_observacao[no])
        self.assertEqual(cobertura("B1"), "Agora")
        self.assertEqual(cobertura("A3"), "Nunca")
        m.avancar()
        self.assertEqual(cobertura("B1"), "1–3")
        self.assertEqual(cobertura("A3"), "Agora")
        m.recuar()
        self.assertEqual(cobertura("B1"), "Agora")
        self.assertEqual(cobertura("A3"), "Nunca")

    def test_destinos_dos_quatro_perfis(self):
        casos = [
            ("03_cooperacao", 6, "Regresso ao posto", "C2"),
            ("10_guarda", 3, "Guarda BEM1", "B1"),
            ("11_perimetral", 1, "Ronda BEM1", "A3"),
            ("12_explorador", 4, "Explora", "A2"),
            ("09_recargas", 1, "A carregar: R1", None),
        ]
        for nome, tempo, acao, destino in casos:
            with self.subTest(cenario=nome):
                m = Missao(CENARIOS / f"{nome}.json", "cooperativa", "astar", "referencia")
                for _ in range(tempo):
                    m.avancar()
                self.assertEqual(info_drone(m.sim, m.sim.drones["DR1"]), (acao, destino))

    def test_patrulha_interrompida_e_retomada(self):
        m = Missao(CENARIOS / "12_explorador.json", "cooperativa", "astar", "referencia")
        for _ in range(23):
            m.avancar()
        self.assertEqual(info_drone(m.sim, m.sim.drones["DR1"]), ("Perseguir: IN1", None))
        m.avancar()
        m.avancar()
        self.assertEqual(info_drone(m.sim, m.sim.drones["DR1"]), ("Explora", "B5"))

    def test_equivalencia_terminal(self):
        for alg in ("bfs", "dfs", "ucs", "gulosa", "astar"):
            with self.subTest(algoritmo=alg):
                args = CENARIOS / "03_cooperacao.json", "cooperativa", alg, "risco", 4
                terminal = criar(*args)
                terminal.executar()
                janela = Missao(*args)
                while janela.avancar():
                    pass
                self.assertEqual(terminal.registo, janela.sim.registo)
                esperado = terminal.resultados()
                obtido = janela.sim.resultados()
                for dados in (esperado, obtido):
                    dados.pop("tempo_pesquisa_ms", None)
                self.assertEqual(esperado, obtido)
                self.assertIsNone(registo_gui.get())
                self.assertTrue(any(procuras for _, procuras in janela.historico))

    def test_rever_passo(self):
        janela = Missao(CENARIOS / "02_dinamico.json", "direta", "astar", "referencia", 4)
        self.assertTrue(janela.avancar())
        passo = janela.sim
        janela.recuar()
        self.assertEqual(janela.sim.tempo, 0)
        self.assertEqual(passo.tempo, 1)
        self.assertTrue(janela.avancar())
        self.assertIs(janela.sim, passo)

    def test_observacao_ao_recuar(self):
        m = Missao(CENARIOS / "08_barreiras.json", "barreiras", "astar", "referencia")
        inicial = m.sim.ultima_observacao.copy()
        m.avancar()
        self.assertEqual(m.sim.ultima_observacao["A1"], 1)
        m.recuar()
        self.assertEqual(m.sim.ultima_observacao, inicial)
        self.assertEqual(m.sim.ultima_observacao["A1"], 0)

    def test_salas_e_entradas(self):
        for nome in ("01_basico", "06_novo_intruso"):
            sim = Missao(CENARIOS / (nome + ".json"), "direta", "bfs", "referencia").sim
            pontos = disposicao(sim.ambiente)
            self.assertEqual(set(pontos), set(sim.ambiente.grafo))
            self.assertEqual(len(set(pontos.values())), len(pontos))
            for k, intruso in sim.intrusos.items():
                if intruso.tempo_entrada > 0:
                    self.assertNotIn(k, presentes(sim))


class TestGraficos(unittest.TestCase):
    def test_dimensoes_das_folhas(self):
        from gui.graficos import IMAGENS, ORIENTAVEIS, PASTA, TAMANHOS
        from agentes import PERFIS_DRONES
        from struct import unpack
        for pasta, colunas, linhas in [(PASTA, len(IMAGENS), 1), (PASTA / "direcoes", 8, len(ORIENTAVEIS)),
                                        (PASTA / "perfis", 8, len(PERFIS_DRONES))]:
            for n in TAMANHOS:
                with (pasta / f"{n}.png").open("rb") as ficheiro:
                    cabecalho = ficheiro.read(26)
                self.assertEqual(unpack(">II", cabecalho[16:24]), (n * colunas, n * linhas))
                self.assertEqual(cabecalho[25], 6)  # PNG com transparência RGBA

    def test_imagens_dos_quatro_perfis(self):
        from gui.graficos import imagem_agente
        sim = Missao(CENARIOS / "14_quatro_perfis.json", "cooperativa", "astar", "referencia").sim
        self.assertEqual([imagem_agente(sim, f"DR{i}") for i in range(1, 5)],
                         ["sentinela", "guarda", "perimetral", "explorador"])

    def test_estados_dos_agentes(self):
        from gui.graficos import imagem_agente
        sim = Missao(CENARIOS / "09_recargas.json", "cooperativa", "astar", "referencia").sim
        self.assertEqual(imagem_agente(sim, "DR1"), "sentinela")
        sim.passo()
        self.assertEqual(imagem_agente(sim, "DR1"), "a_carregar")
        sim.drones["DR1"].estado = "sem_energia"
        self.assertEqual(imagem_agente(sim, "DR1"), "sem_energia")
        self.assertEqual(imagem_agente(sim, "IN1"), "recolhedor")
        self.assertEqual(imagem_agente(sim, "IN2"), "oportunista")
        sim.intrusos["IN1"].bens_recolhidos.append("BEM1")
        self.assertEqual(imagem_agente(sim, "IN1"), "com_bem")


class TestDirecoes(unittest.TestCase):
    def test_oito_sentidos(self):
        from gui.graficos import direcao
        destinos = [(1, 0), (1, 1), (0, 1), (-1, 1),
                    (-1, 0), (-1, -1), (0, -1), (1, -1)]
        for indice, destino in enumerate(destinos):
            self.assertEqual(direcao((0, 0), destino), indice)

    def test_travessia_curva_e_historico(self):
        m = Missao(CENARIOS / "03_cooperacao.json", "cooperativa", "bfs", "referencia")
        self.assertEqual(m.rumos, {})
        m.avancar()
        self.assertEqual(m.rumos["DR1"], ("C2", "B2"))
        self.assertEqual(m.rumos["IN2"], ("F6", "F5"))
        self.assertNotIn("DR2", m.rumos)
        for _ in range(3):
            m.avancar()
        self.assertEqual(m.rumos["IN2"], ("F4", "E4"))
        m.recuar()
        self.assertEqual(m.rumos["IN2"], ("F5", "F4"))
        m.avancar()
        self.assertEqual(m.rumos["IN2"], ("F4", "E4"))


class TestIntegracao(unittest.TestCase):
    def test_arranque_gui_com_argumentos(self):
        from unittest.mock import patch, Mock
        import main
        gui = Mock()
        argv = ["main.py", "--gui", "cenarios/03_cooperacao.json", "direta",
                "bfs", "risco", "--semente", "0"]
        with patch.dict(sys.modules, {"tkinter": Mock(), "gui.interface": gui}), patch.object(sys, "argv", argv):
            main.main()
        gui.abrir.assert_called_once_with(argv[2], "direta", "bfs", "risco", 0)

    def test_terminal_sem_tkinter(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        import main
        argv = ["main.py", str(CENARIOS / "01_basico.json"), "--silencioso"]
        with patch.dict(sys.modules, {"tkinter": None}), patch.object(sys, "argv", argv), redirect_stdout(StringIO()) as texto:
            main.main()
        self.assertIn("Estratégia: direta", texto.getvalue())
        self.assertIn("Resultados da missão", texto.getvalue())


class TestCoordenadas(unittest.TestCase):
    def test_salas_do_cenario_basico(self):
        sim = Missao(CENARIOS / "01_basico.json", "direta", "bfs", "referencia").sim
        self.assertEqual(disposicao(sim.ambiente)["CorredorA"], (2, 0.35))
        self.assertEqual(disposicao(sim.ambiente)["Saida"], (4, 1))

    def test_coordenadas_prevalecem_sem_alterar_custos(self):
        from ambiente import Ambiente
        from gui.missao_gui import grelha
        a = Ambiente()
        a.adicionar_ligacao("A1", "A2", 7)
        self.assertTrue(grelha(a))
        self.assertEqual(disposicao(a)["A2"], (1, 0))
        a.definir_coordenadas({"A1": [-4, 3], "A2": [1.5, 6]})
        self.assertFalse(grelha(a))
        self.assertEqual(disposicao(a)["A1"], (-4, 3))
        self.assertEqual(a.vizinhos("A1")["A2"], 7)

    def test_coordenadas_invalidas(self):
        from ambiente import Ambiente
        a = Ambiente()
        a.adicionar_ligacao("X", "Y", 1)
        for pontos in (None, {"X": [1, 2]}, {"X": [1, 2], "Z": [3, 4]},
                       {"X": [1, 2], "Y": [1, 2]}, {"X": [1, "2"], "Y": [0, 0]},
                       {"X": [1, 2], "Y": [float("inf"), 0]}):
            with self.subTest(pontos=pontos), self.assertRaises(ValueError):
                a.definir_coordenadas(pontos)
