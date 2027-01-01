"""Barreiras temporárias, eventos do edifício e intervenções na janela."""
from pathlib import Path
import json
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from agentes import Drone, Intruso
from ambiente import Ambiente
from gui.missao_gui import CENARIOS, CENARIOS_ANTIGOS, Missao, alcance
from configuracao import criar
from coordenacao import preve_captura, travessias_previstas
from simulacao import Simulacao


class TestBarreiras(unittest.TestCase):
    def setUp(self):
        a = self.a = Ambiente()
        a.adicionar_ligacao("A", "B", 2)
        a.adicionar_ligacao("B", "S")
        a.adicionar_ligacao("A", "S")
        a.adicionar_saida("S")
        a.adicionar_barreira("A", "B")
        a.adicionar_barreira("B", "S")
        a.adicionar_porta("A", "S")
        self.chave = frozenset(("A", "B"))
        self.d = Drone("DR1", "A", 2, 100, 100, 2, .5, 10, 5, 2, .5, 1)
        self.i = Intruso("IN1", "B", 1, "recolhedor")
        self.s = Simulacao(a, [self.d], [self.i], perseguicao=False)
        self.i.primeira_detecao = 0
        self.d.alvo = "IN1"

    def ativar(self):
        self.s.ativar_barreira("DR1", "A", "B")

    def instante(self, t):
        self.s.tempo = t
        self.s._aplicar_eventos()

    def test_alcance_com_barreira_temporaria_e_assimetrico(self):
        self.d.alcance_deteccao = self.i.alcance_deteccao = 1
        self.ativar()
        self.assertIn("B", alcance(self.s, "DR1"))
        self.assertNotIn("A", alcance(self.s, "IN1"))
        self.assertFalse(self.s._drones_visiveis(self.i))
        self.assertNotIn("B", self.a.vizinhos("A"))
        self.assertIn("B", self.a.mapa_voo().vizinhos("A"))

    def test_prazo_consumo_e_intervalo(self):
        self.ativar()
        self.assertEqual(self.d.energia_atual, 95)
        self.assertEqual(self.s.resultados()["drones"]["DR1"]["energia_consumida"], 5)
        self.instante(4)
        self.assertNotIn("A", self.a.vizinhos("B"))
        self.assertIn("A", self.a.mapa_voo().vizinhos("B"))
        self.instante(5)
        self.assertIn("A", self.a.vizinhos("B"))
        self.instante(9)
        with self.assertRaises(ValueError):
            self.ativar()
        self.instante(10)
        self.ativar()
        self.assertEqual(self.d.energia_atual, 90)

    def test_libertacao_pelo_drone_e_limite_por_drone(self):
        self.ativar()
        with self.assertRaises(ValueError):
            self.s.desativar_barreira("DR2", "B", "A")
        with self.assertRaisesRegex(ValueError, "já controla"):
            self.s.ativar_barreira("DR1", "B", "S")
        self.s.desativar_barreira("DR1", "B", "A")
        self.assertFalse(self.a.barreira_ativa(self.chave))
        with self.assertRaises(ValueError):
            self.ativar()
        self.assertEqual(self.d.energia_atual, 95)

    def test_recusas_sem_custo(self):
        self.i.primeira_detecao = None
        with self.assertRaisesRegex(ValueError, "detetado"):
            self.ativar()
        self.i.primeira_detecao = 0
        self.d.alcance_deteccao = 0
        with self.assertRaisesRegex(ValueError, "alcance"):
            self.s.ativar_barreira("DR1", "B", "S")
        self.a.alterar_porta("A", "S", False)
        with self.assertRaisesRegex(ValueError, "evacuação"):
            self.ativar()
        self.assertEqual(self.d.energia_atual, 100)
        self.d.energia_atual = 4
        with self.assertRaisesRegex(ValueError, "Bateria"):
            self.ativar()
        self.assertEqual(self.d.energia_atual, 4)
        self.assertEqual(self.d.proxima_ativacao_barreira, 0)
        self.assertFalse(self.a.barreiras_temporarias)

    def test_eventos_antigos_nao_libertam_bloqueio_do_drone(self):
        evento = dict(tempo=1, tipo="barreira", origem="A", destino="B", ativa=False)
        self.s = Simulacao(self.a, [self.d], [self.i], perseguicao=False, eventos=[evento])
        self.ativar()
        self.instante(1)
        self.assertNotIn("B", self.a.vizinhos("A"))
        self.instante(5)
        self.assertIn("B", self.a.vizinhos("A"))

    def test_evento_exige_libertar_rota(self):
        self.ativar()
        self.s.eventos = [dict(tempo=1, tipo="porta", origem="A", destino="S", aberta=False)]
        self.instante(1)
        self.assertNotIn("S", self.a.vizinhos("A"))
        self.assertIn("B", self.a.vizinhos("A"))
        self.assertTrue(self.a.existe_rota_saida("A"))

    def test_travessia_em_curso_e_captura(self):
        self.s.atribuir_percurso("IN1", ["B", "A"])
        self.assertTrue(self.s._tentar_iniciar("IN1"))
        self.ativar()
        self.s._avancar_travessias()
        self.s._avancar_travessias()
        self.s._resolver_intrusos()
        self.assertEqual(self.i.estado, "capturado")
        self.assertFalse(self.a.barreiras_temporarias)

    def test_fuga_liberta_barreira(self):
        self.ativar()
        self.i.posicao = "S"
        self.i.objetivo = "saida"
        self.s._resolver_intrusos()
        self.assertEqual(self.i.estado, "fugido")
        self.assertFalse(self.a.barreiras_temporarias)

    def test_cenarios_sem_ativacao_externa(self):
        for caminho in (*CENARIOS.glob("*.json"), *CENARIOS_ANTIGOS.rglob("*.json")):
            with self.subTest(cenario=caminho.name):
                dados = json.loads(caminho.read_text(encoding="utf-8"))
                self.assertFalse(any(b.get("ativa") for b in dados["barreiras"]))
                self.assertFalse(any(e["tipo"] == "barreira" for e in dados.get("eventos", [])))
                sim = Simulacao.carregar(caminho)
                self.assertFalse(any(sim.ambiente.barreira_ativa(k) for k in sim.ambiente.barreiras))


class TestPrevisaoCaptura(unittest.TestCase):
    cenario_13 = CENARIOS / "13_portas_e_barreiras.json"

    def test_cenario_13_so_recupera_o_bem_com_barreira(self):
        for modo in ("direta", "cooperativa", "economica", "barreiras"):
            with self.subTest(modo=modo):
                s = criar(self.cenario_13, modo, "astar", "referencia")
                s.executar()
                i = s.intrusos["IN1"]
                ativacoes = [t for t, msg in s.registo if "ativou barreira" in msg]
                if modo == "barreiras":
                    self.assertEqual(ativacoes, [2])
                    self.assertEqual((i.estado, i.posicao, i.tempo_resolucao), ("capturado", "B5", 10))
                    self.assertEqual(i.bens_largados, ["BEM1"])
                    self.assertTrue(s.ambiente.bens["BEM1"]["disponivel"])
                    self.assertEqual(s.ambiente.bens["BEM1"]["local"], "B5")
                else:
                    self.assertEqual(ativacoes, [])
                    self.assertEqual((i.estado, i.posicao, i.tempo_resolucao), ("fugido", "B6", 7))
                    self.assertEqual(i.bens_recolhidos, ["BEM1"])

    def test_dispensa_barreira_quando_o_desvio_permite_captura_em_b4(self):
        # Com os dois corredores mais curtos, o drone chega a B4 a tempo.
        dados = json.loads(self.cenario_13.read_text(encoding="utf-8"))
        for aresta in dados["mapa"]["arestas"]:
            if {aresta["origem"], aresta["destino"]} in ({"A4", "A5"}, {"A5", "B5"}):
                aresta["comprimento"] = 1
        s = criar(dados, "barreiras", "astar", "referencia")
        s.executar()
        self.assertFalse(any("ativou barreira" in msg for _, msg in s.registo))
        self.assertIn((5, "IN1 capturado em B4"), s.registo)
        self.assertEqual(s.drones["DR1"].proxima_ativacao_barreira, 0)

    def test_encontro_exige_mesmo_no_e_instante(self):
        fuga = [("A", "B", 0, 3), ("B", "C", 3, 5)]
        primeiro = [("D", "B", 0, 2)]
        segundo = [("E", "B", 0, 3)]
        self.assertFalse(preve_captura(fuga, [primeiro]))
        self.assertTrue(preve_captura(fuga, [primeiro, segundo]))

    def test_cruzamento_exige_sobreposicao_das_travessias(self):
        fuga = [("A", "B", 0, 3)]
        self.assertTrue(preve_captura(fuga, [[("B", "A", 2, 4)]]))
        self.assertFalse(preve_captura(fuga, [[("B", "A", 4, 6)]]))

    def test_ultrapassagem_respeita_o_progresso_atual(self):
        a = Ambiente()
        a.adicionar_ligacao("A", "B", 8)
        mov = {"origem": "A", "destino": "B", "tempo_restante": 3}
        fuga = list(travessias_previstas(a, ["B"], 1, mov))
        self.assertEqual(fuga, [("A", "B", -5, 3)])
        for velocidade, captura in [(2, False), (4, True)]:
            voo = travessias_previstas(a, ["A", "B"], velocidade)
            self.assertEqual(preve_captura(fuga, [voo]), captura)

    def test_porta_fechada_invalida_o_resto_do_plano(self):
        a = Ambiente()
        a.adicionar_ligacao("A", "B", 2)
        a.adicionar_ligacao("B", "C", 1)
        a.adicionar_porta("B", "C", False)
        mov = {"origem": "A", "destino": "B", "tempo_restante": 1}
        voo = list(travessias_previstas(a, ["B", "C"], 1, mov))
        self.assertEqual(voo, [("A", "B", -1, 1)])


class TestEscolhaBarreira(unittest.TestCase):
    def setUp(self):
        self.s = criar(CENARIOS_ANTIGOS / "08_barreiras.json", "cooperativa", "astar", "referencia")
        self.s.passo()
        self.s._atualizar_perseguicao()
        self.c = self.s.estrategia
        self.d1, self.d2 = self.s.drones.values()
        self.vistos = {"IN1": "B2"}

    def test_maior_atraso_e_margem_sem_executar(self):
        p = self.s.proposta_barreira
        self.assertEqual((p["origem"], p["destino"], p["beneficio"]), ("B3", "B4", 4))
        self.assertEqual(p["drone"], "DR2")
        self.assertEqual(self.d1.alvo, "IN1")
        self.assertEqual(self.d2.energia_atual, 100)
        self.assertFalse(self.s.ambiente.barreiras_temporarias)
        self.assertEqual(self.d2.proxima_ativacao_barreira, 0)
        self.assertIsNone(self.s.propor_barreira({}))

    def test_respeita_intervalo_alcance_e_regresso(self):
        self.d2.proxima_ativacao_barreira = 10
        self.assertEqual(self.s.propor_barreira(self.vistos)["drone"], "DR1")
        self.d1.alcance_deteccao = 0
        self.assertIsNone(self.s.propor_barreira(self.vistos))
        self.d2.proxima_ativacao_barreira = 0
        self.d2.energia_atual = 16
        self.assertIsNone(self.s.propor_barreira(self.vistos))

    def test_exclui_intercecao_a_tempo_e_atraso_insuficiente(self):
        a = self.s.ambiente
        opcoes = self.c.avaliar_barreiras(a, self.vistos, 5)
        self.assertEqual([o["beneficio"] for o in opcoes], [4, 3])
        self.assertIsNone(self.c.escolher_barreira(a, opcoes, {self.d2: 10}, {"B5": 3}))
        self.assertIsNotNone(self.c.escolher_barreira(a, opcoes, {self.d2: 10}, {"B5": 4}))
        self.assertIsNone(self.c.escolher_barreira(a, [dict(opcoes[0], beneficio=1)], {self.d2: 10}, {}))

    def test_empate_estavel(self):
        a = self.s.ambiente
        opcoes = self.c.avaliar_barreiras(a, self.vistos, 5)
        p = self.c.escolher_barreira(a, opcoes[::-1], {self.d2: 25, self.d1: 25}, {})
        self.assertEqual(p["drone"], "DR1")

    def test_previsao_nao_altera_missao(self):
        def executar(prever):
            s = criar(CENARIOS_ANTIGOS / "08_barreiras.json", "cooperativa", "astar", "referencia")
            s.prever_barreiras = prever
            s.executar()
            return [(t, msg) for t, msg in s.registo if not msg.startswith("Proposta ")], [
                d.energia_atual for d in s.drones.values()]
        self.assertEqual(executar(True), executar(False))


class TestCooperativaComBarreiras(unittest.TestCase):
    caminho = CENARIOS_ANTIGOS / "08_barreiras.json"

    def test_decisao_antes_da_partida_e_custo_unico(self):
        s = criar(self.caminho, "barreiras", "astar", "referencia")
        s.prever_barreiras = False
        s.passo()
        self.assertFalse(s.ambiente.barreiras_temporarias)
        s.passo()
        chave = frozenset(("B3", "B4"))
        self.assertEqual(s.ambiente.barreiras_temporarias[chave],
                         {"drone": "DR2", "alvo": "IN1", "fim": 6})
        self.assertIsNone(s.proposta_barreira)
        self.assertNotIn("B4", s.ambiente.vizinhos("B3"))
        self.assertIn("B4", s.ambiente.mapa_voo().vizinhos("B3"))
        self.assertEqual(s.drones["DR2"].energia_atual, 100 - 5 - 4 * 2)
        self.assertEqual(s.drones["DR2"].proxima_ativacao_barreira, 11)
        self.assertTrue(any("ativou barreira" in msg for _, msg in s.alteracoes_do_passo))
        s.passo()
        self.assertNotIn("IN1", s.movimentos)
        self.assertFalse(any("ativou barreira" in msg for _, msg in s.alteracoes_do_passo))
        self.assertEqual(sum("ativou barreira" in msg for _, msg in s.registo), 1)

    def test_estrategias_independentes(self):
        for modo in ("direta", "cooperativa", "barreiras"):
            with self.subTest(modo=modo):
                s = criar(self.caminho, modo, "astar", "referencia")
                s.executar()
                ativacoes = [t for t, msg in s.registo if "ativou barreira" in msg]
                self.assertEqual(ativacoes, [1] if modo == "barreiras" else [])
                self.assertEqual(s.intrusos["IN1"].estado,
                                 "capturado" if modo == "barreiras" else "fugido")
                self.assertFalse(s.ambiente.barreiras_temporarias)

    def test_recuar_e_avancar_nao_repete_consumo(self):
        m = Missao(self.caminho, "barreiras", "astar", "referencia")
        m.avancar()
        m.avancar()
        energia = m.sim.drones["DR2"].energia_atual
        m.recuar()
        self.assertFalse(m.sim.ambiente.barreiras_temporarias)
        m.avancar()
        self.assertEqual(m.sim.drones["DR2"].energia_atual, energia)
        self.assertTrue(m.sim.ambiente.barreiras_temporarias)

    def cenario_sem_captura_precoce(self):
        # Fazer o DR2 seguir por C2 para testar a reabertura sem capturar o IN1 em B3--C3.
        dados = json.loads(self.caminho.read_text(encoding="utf-8"))
        for aresta in dados["mapa"]["arestas"]:
            if {aresta["origem"], aresta["destino"]} == {"C2", "C3"}:
                aresta["comprimento"] = 1
        return dados

    def test_liberta_durante_o_desvio_sem_repor_intervalo(self):
        m = Missao(self.cenario_sem_captura_precoce(), "barreiras", "astar", "referencia")
        chave = frozenset(("B3", "B4"))
        for _ in range(4):
            m.avancar()
        self.assertEqual(m.sim.ambiente.barreiras_temporarias[chave]["fim"], 6)
        self.assertEqual(m.sim.movimentos["IN1"]["destino"], "C3")
        m.avancar()
        self.assertIn("B4", m.sim.ambiente.vizinhos("B3"))
        self.assertEqual(m.sim.drones["DR2"].proxima_ativacao_barreira, 11)
        self.assertIn((4, "DR2 libertou barreira B3-B4 (já não atrasa a fuga)"), m.sim.registo)
        self.assertEqual(m.sim.movimentos["IN1"]["destino"], "C3")
        m.recuar()
        self.assertIn(chave, m.sim.ambiente.barreiras_temporarias)

    def test_sem_observacao_mantem_ate_ao_prazo(self):
        s = criar(self.cenario_sem_captura_precoce(), "barreiras", "astar", "referencia")
        s.executar(max_passos=2)
        for drone in s.drones.values():
            drone.alcance_deteccao = 0
        while s.tempo < 5:
            s.passo()
        self.assertTrue(s.ambiente.barreiras_temporarias)
        s.passo()
        self.assertFalse(s.ambiente.barreiras_temporarias)
        self.assertIn((6, "DR2 libertou barreira B3-B4 (prazo terminado)"), s.registo)

    def test_mantem_um_passo_de_atraso_e_respeita_travessia(self):
        s = criar(self.caminho, "barreiras", "astar", "referencia")
        s.executar(max_passos=2)
        chave = frozenset(("B3", "B4"))
        def libertar(restante):
            movimento = {"IN1": {"destino": "B3", "tempo_restante": restante}}
            return s.estrategia.deve_libertar(s.ambiente, chave, {"IN1": "B3"}, 3, movimento)
        self.assertFalse(libertar(2))
        self.assertTrue(libertar(3))
        self.assertIn(chave, s.ambiente.barreiras_temporarias)

    def test_desvio_igualmente_rapido_liberta_sem_alterar_outros_bloqueios(self):
        s = criar(self.caminho, "barreiras", "astar", "referencia")
        s.executar(max_passos=2)
        chave = frozenset(("B3", "B4"))
        outra = frozenset(("B4", "B5"))
        s.ambiente.barreiras_temporarias[outra] = {"drone": "DR1", "alvo": "IN1", "fim": 7}
        s.ambiente.adicionar_ligacao("B3", "B5", 2)
        self.assertTrue(s.estrategia.deve_libertar(s.ambiente, chave, {"IN1": "B3"}, 2, {}))
        self.assertEqual(set(s.ambiente.barreiras_temporarias), {chave, outra})
