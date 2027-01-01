# TESTES DA PERSEGUIÇÃO DIRETA
# Correr a partir da pasta do projeto:   python3 -m unittest discover -s testes -v

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from ambiente import Ambiente
from configuracao import criar
from agentes import Drone, Intruso
from coordenacao import (CoordenacaoCooperativa, CooperativaEconomica, PerseguicaoDireta,
                         custo_previsto_tarefa, saltos_ate)


def linha():
    # A - B - C - D - E (comprimento 1 cada), com porta em C-D
    a = Ambiente()
    for u, v in [("A", "B"), ("B", "C"), ("C", "D"), ("D", "E")]:
        a.adicionar_ligacao(u, v, 1)
    a.adicionar_porta("C", "D", True)
    return a


def drone(id, pos, alcance=2, velocidade=1):
    return Drone(id, pos, velocidade, 100, 100, 2, 0.5, 10, 5, 2, 0.5, 1, alcance_deteccao=alcance)


def intruso(id, pos):
    return Intruso(id, pos, 1, "recolhedor")


class TestCustoPrevisto(unittest.TestCase):
    def test_primeiro_voo_nao_altera_estado(self):
        d = drone("DR1", "A")
        self.assertEqual(custo_previsto_tarefa(d, 3, 2), {
            "ativacao": 5, "voo": 6, "espera": 1, "total": 12,
            "se_ficar_parado": 0, "adicional": 12,
        })
        self.assertFalse(d.foi_ativado)
        self.assertEqual(d.energia_atual, 100)

    def test_drone_ativo_desconta_alternativa_de_ficar_parado(self):
        d = drone("DR1", "A")
        d.foi_ativado = True
        d.custo_voo = 3
        self.assertEqual(custo_previsto_tarefa(d, 3, 2), {
            "ativacao": 0, "voo": 9, "espera": 1, "total": 10,
            "se_ficar_parado": 2.5, "adicional": 7.5,
        })

    def test_esperar_na_saida_sem_voar(self):
        d = drone("DR1", "A")
        self.assertEqual(custo_previsto_tarefa(d, 0, 4)["total"], 0)
        d.foi_ativado = True
        custo = custo_previsto_tarefa(d, 0, 4)
        self.assertEqual(custo["total"], 2)
        self.assertEqual(custo["adicional"], 0)

    def test_previsao_coincide_com_simulacao(self):
        from simulacao import Simulacao
        d = drone("DR1", "A")
        s = Simulacao(linha(), [d], [], perseguicao=False)
        rota = PerseguicaoDireta().procurar_percurso(s.ambiente, "A", "C", d.velocidade)
        previsto = custo_previsto_tarefa(d, rota["custo"], 1)
        s.atribuir_percurso(d.id, rota["caminho"])
        for _ in range(3):
            s.passo()
        self.assertEqual(previsto["total"], s.resultados()["custo_total"])

    def test_passos_invalidos(self):
        for tempos in [(-1, 0), (1, -1), (1.5, 0)]:
            with self.assertRaises(ValueError):
                custo_previsto_tarefa(drone("DR1", "A"), *tempos)


class TestPerseguidoresEconomicos(unittest.TestCase):
    def setUp(self):
        self.a = linha()
        self.c = CooperativaEconomica()
        self.c.conhecimento = {"IN1": "E"}
        self.rapido = drone("DR1", "D")   # 1 passo
        self.barato = drone("DR2", "B")   # 3 passos
        self.barato.foi_ativado = True
        self.lento = drone("DR3", "A")    # 4 passos
        self.lento.foi_ativado = True
        self.lento.custo_voo = 0.6

    def test_inclui_dois_passos_de_atraso_mas_exclui_tres(self):
        drones = [self.lento, self.barato, self.rapido]
        planos, livres = self.c.atribuir_perseguidores(self.a, drones)
        self.assertEqual(set(planos), {"DR2"})
        self.assertEqual(planos["DR2"]["custo"], 3)
        self.assertEqual(set(livres), {"DR1", "DR3"})
        original = CoordenacaoCooperativa()
        original.conhecimento = self.c.conhecimento.copy()
        self.assertEqual(set(original.atribuir_perseguidores(self.a, drones)[0]), {"DR1"})

    def test_compara_custo_adicional_e_nao_total(self):
        self.barato.custo_voo = 2.5  # total 7,5 mas adicional 6, contra 7 do DR1
        planos, _ = self.c.atribuir_perseguidores(self.a, [self.rapido, self.barato])
        self.assertEqual(set(planos), {"DR2"})

    def test_empate_por_tempo_e_depois_identificador(self):
        self.rapido.foi_ativado = True
        self.barato.custo_voo = 1  # ambos custam mais 1,5 do que ficar parados
        outro = drone("DR0", "D")
        outro.foi_ativado = True
        planos, _ = self.c.atribuir_perseguidores(self.a, [self.rapido, self.barato, outro])
        self.assertEqual(set(planos), {"DR0"})

    def test_recalcula_limite_por_alvo_e_respeita_reservas(self):
        self.a.adicionar_ligacao("E", "F", 6)
        self.c.conhecimento.update(IN2="F", IN3="D")
        planos, livres = self.c.atribuir_perseguidores(
            self.a, [self.rapido, self.barato], alvos_reservados={"IN3"})
        self.assertEqual({k: p["alvo"] for k, p in planos.items()}, {"DR2": "IN1", "DR1": "IN2"})
        self.assertEqual(livres, {})

    def test_sem_rota(self):
        self.a.alterar_porta("C", "D", False)
        planos, livres = self.c.atribuir_perseguidores(self.a, [self.barato])
        self.assertEqual(planos, {})
        self.assertIn("DR2", livres)

    def test_tolerancia_configuravel(self):
        c = CooperativaEconomica(tolerancia=0)
        c.conhecimento = self.c.conhecimento.copy()
        planos, _ = c.atribuir_perseguidores(self.a, [self.barato, self.rapido])
        self.assertEqual(set(planos), {"DR1"})
        for invalida in (-1, 1.5, True):
            with self.assertRaises(ValueError):
                CooperativaEconomica(tolerancia=invalida)


class TestDecisoesEconomicas(unittest.TestCase):
    def setUp(self):
        self.a = linha()
        self.a.adicionar_saida("E")
        self.c = CooperativaEconomica()
        self.c.conhecimento = {"IN1": "B"}
        self.c.velocidades_detetadas = {"IN1": 1}

    def intercetar(self, *drones):
        livres = {d.id: d for d in drones}
        return self.c.atribuir_intercetores(self.a, livres)

    def test_espera_pode_tornar_o_voo_mais_curto_mais_caro(self):
        cedo = drone("DR1", "D")
        cedo.custo_parado = 3  # 5 + 2 + 2 × 3 = 13
        a_tempo = drone("DR2", "B")  # 5 + 6 = 11
        tarde = drone("DR3", "A")
        tarde.custo_ativacao = tarde.custo_voo = 0
        planos = self.intercetar(cedo, a_tempo, tarde)
        self.assertEqual(set(planos), {"DR2"})
        self.assertEqual(planos["DR2"]["custo"], 3)
        self.assertFalse(self.intercetar(tarde))

    def test_saida_ocupada_dispensa_ativacao(self):
        guarda = drone("DR2", "E")
        planos = self.intercetar(drone("DR1", "D"), guarda)
        self.assertEqual(planos["DR2"]["caminho"], ["E"])
        self.assertFalse(guarda.foi_ativado)

    def test_intercetores_nao_duplicam_saida_reservada_em_transito(self):
        self.c.planos = self.intercetar(drone("DR1", "D"))
        planos = self.c.decidir_todos(self.a, [drone("DR2", "C"), drone("DR3", "D")], ["DR1"])
        self.assertEqual(sum(p is not None for p in planos.values()), 1)
        self.assertEqual(self.c.planos["DR1"]["tipo"], "intercetar")

    def test_troca_so_quando_atinge_poupanca_minima(self):
        atual, novo = drone("DR1", "D"), drone("DR2", "D")
        self.c.planos = self.intercetar(atual)
        novo.custo_ativacao -= 0.5
        self.assertIn("DR1", self.intercetar(atual, novo))
        novo.custo_ativacao -= 0.5
        self.assertIn("DR2", self.intercetar(atual, novo))

    def test_intercetor_atrasado_perde_a_tarefa(self):
        atual = drone("DR1", "D")
        self.c.planos = self.intercetar(atual)
        self.c.conhecimento["IN1"] = "D"
        atual.posicao = "C"
        self.assertIn("DR2", self.intercetar(atual, drone("DR2", "D")))

    def test_perseguidor_mantem_tarefa_com_rota_atualizada(self):
        atual, novo = drone("DR2", "C"), drone("DR1", "C")
        self.c.planos, _ = self.c.atribuir_perseguidores(self.a, [atual])
        self.c.conhecimento["IN1"] = "A"
        novo.custo_ativacao -= 0.5
        planos, _ = self.c.atribuir_perseguidores(self.a, [atual, novo])
        self.assertEqual(planos["DR2"]["caminho"], ["C", "B", "A"])
        self.c.conhecimento["IN1"] = "E"
        atual.posicao, novo.posicao = "A", "D"
        planos, _ = self.c.atribuir_perseguidores(self.a, [atual, novo])
        self.assertIn("DR1", planos)

    def test_empate_evitar_ativar_outro_drone(self):
        novo, ativo = drone("DR1", "C"), drone("DR2", "C")
        ativo.foi_ativado = True
        novo.custo_ativacao = novo.custo_parado = ativo.custo_parado = 0
        planos, _ = self.c.atribuir_perseguidores(self.a, [novo, ativo])
        self.assertIn("DR2", planos)

    def test_poupanca_invalida(self):
        for valor in (-1, float("nan"), float("inf"), True):
            with self.assertRaises(ValueError):
                CooperativaEconomica(poupanca_minima=valor)


class TestSobrevoo(unittest.TestCase):
    def test_perseguicao_usa_mapa_de_voo_sem_mudar_a_detecao(self):
        a = linha()
        a.adicionar_barreira("C", "D", True)
        a.adicionar_saida("E")
        for alg, h in [("bfs", "referencia"), ("astar", "referencia"),
                       ("astar", "obstaculos"), ("astar", "risco")]:
            with self.subTest(algoritmo=alg, heuristica=h):
                estrategia = PerseguicaoDireta(alg, h)
                estrategia.conhecimento["IN1"] = "D"
                plano = estrategia.decidir(a, drone("DR1", "C"))
                self.assertEqual(plano["caminho"], ["C", "D"])
                self.assertEqual(plano["custo"], 1)
        self.assertNotIn("D", saltos_ate(a, "C", 2))
        self.assertFalse(a.existe_rota_saida("C"))
        a.alterar_porta("C", "D", False)
        self.assertIsNone(estrategia.decidir(a, drone("DR1", "C")))

    def test_intercetor_sobrevoa_mas_previsao_respeita_barreira(self):
        a = linha()
        a.adicionar_saida("A")
        a.adicionar_saida("E")
        a.adicionar_barreira("C", "D", True)
        estrategia = CoordenacaoCooperativa()
        estrategia.conhecimento["IN1"] = "C"
        estrategia.velocidades_detetadas["IN1"] = 1
        # A saída E parece mais perto pelo ar, mas o intruso só alcança A.
        a.adicionar_ligacao("A", "B", 2)
        planos = estrategia.atribuir_intercetores(a, {"DR1": drone("DR1", "D", velocidade=3)})
        self.assertEqual(planos["DR1"]["caminho"], ["D", "C", "B", "A"])


class TestSaltos(unittest.TestCase):
    def test_limite_de_saltos(self):
        self.assertEqual(saltos_ate(linha(), "A", 2), {"A": 0, "B": 1, "C": 2})

    def test_barreira_permite_detecao_e_seguimento_mas_porta_corta_ambos(self):
        a = linha()
        a.adicionar_barreira("C", "D", True)
        p = PerseguicaoDireta()
        d = drone("DR1", "B", alcance=2)
        i = intruso("IN1", "D")
        self.assertEqual(p.atualizar_conhecimento(a, [d], [i]), {"IN1": "D"})
        movimento = {"IN1": {"origem": "D", "destino": "C", "tempo_restante": 1}}
        self.assertEqual(p.atualizar_conhecimento(a, [d], [i], movimento), {"IN1": "C"})
        a.alterar_porta("C", "D", False)
        self.assertEqual(p.atualizar_conhecimento(a, [d], [i], movimento), {})
        self.assertEqual(p.atualizar_conhecimento(a, [d], [i]), {})

    def test_porta_fechada_corta_alcance(self):
        a = linha()
        a.alterar_porta("C", "D", False)
        self.assertNotIn("E", saltos_ate(a, "C", 5))


class TestDeteccao(unittest.TestCase):
    def test_intercecao_usa_velocidade_partilhada_apos_detecao(self):
        a = Ambiente()
        a.adicionar_ligacao("A", "S", 6)
        a.adicionar_ligacao("B", "S", 3)
        a.adicionar_saida("S")
        p = CoordenacaoCooperativa()
        livre = drone("DR2", "B", alcance=0)
        i = Intruso("IN1", "A", 3, "recolhedor")
        p.atualizar_conhecimento(a, [livre], [i])
        self.assertEqual(p.velocidades_detetadas, {})
        observador = drone("DR1", "S")
        p.atualizar_conhecimento(a, [observador, livre], [i])
        # O intruso chega em 2 passos e o intercetor em 3.
        self.assertEqual(p.atribuir_intercetores(a, {livre.id: livre}), {})
        i.velocidade = 2
        p.atualizar_conhecimento(a, [livre], [i])
        self.assertEqual(p.velocidades_detetadas, {"IN1": 3})
        # Com nova deteção, ambos chegam em 3 passos.
        p.atualizar_conhecimento(a, [observador, livre], [i])
        self.assertEqual(p.atribuir_intercetores(a, {livre.id: livre})["DR2"]["alvo"], i.id)
        i.estado = "fugido"
        p.atualizar_conhecimento(a, [livre], [i])
        self.assertEqual(p.velocidades_detetadas, {})

    def test_detecta_dentro_do_alcance_e_nao_fora(self):
        p = PerseguicaoDireta()
        det = p.atualizar_conhecimento(linha(), [drone("DR1", "A")], [intruso("IN1", "C"), intruso("IN2", "E")])
        self.assertEqual(det, {"IN1": "C"})
        self.assertEqual(p.conhecimento, {"IN1": "C"})

    def test_segue_intruso_conhecido_ao_chegar_a_origem_da_aresta(self):
        p = PerseguicaoDireta()
        d, i = drone("DR1", "A"), intruso("IN1", "C")
        p.atualizar_conhecimento(linha(), [d], [i])
        d.posicao = "C"
        movimentos = {"IN1": {"origem": "C", "destino": "D"}}
        p.atualizar_conhecimento(linha(), [d], [i], movimentos)
        self.assertEqual(p.decidir(linha(), d)["caminho"], ["C", "D"])
        self.assertEqual(i.posicao, "C")

    def test_travessia_nao_revela_intruso_novo_nem_destino_fora_do_alcance(self):
        p = PerseguicaoDireta()
        d, i = drone("DR1", "C"), intruso("IN1", "C")
        movimentos = {"IN1": {"origem": "C", "destino": "D"}}
        self.assertEqual(p.atualizar_conhecimento(linha(), [d], [i], movimentos), {})
        d.posicao = "A"
        p.atualizar_conhecimento(linha(), [d], [i])
        p.atualizar_conhecimento(linha(), [d], [i], movimentos)
        self.assertEqual(p.conhecimento, {"IN1": "C"})

    def test_conhecimento_e_partilhado(self):
        p = PerseguicaoDireta()
        drones = [drone("DR1", "A"), drone("DR2", "E", alcance=0)]
        p.atualizar_conhecimento(linha(), drones, [intruso("IN1", "B")])
        # DR2 não vê IN1, mas conhece-o e consegue planear
        plano = p.decidir(linha(), drones[1])
        self.assertEqual(plano["alvo"], "IN1")

    def test_esquece_intrusos_capturados(self):
        p = PerseguicaoDireta()
        i = intruso("IN1", "B")
        p.atualizar_conhecimento(linha(), [drone("DR1", "A")], [i])
        i.estado = "capturado"
        p.atualizar_conhecimento(linha(), [drone("DR1", "A")], [i])
        self.assertEqual(p.conhecimento, {})

    def test_esquece_pista_ao_chegar_sem_encontrar(self):
        p = PerseguicaoDireta()
        i = intruso("IN1", "C")
        d = drone("DR1", "A")
        p.atualizar_conhecimento(linha(), [d], [i])
        i.posicao = "E"          # o intruso fugiu para fora do alcance
        d.posicao = "C"          # o drone chega à última posição conhecida
        d.alcance_deteccao = 0
        p.atualizar_conhecimento(linha(), [d], [i])
        self.assertEqual(p.conhecimento, {})


class TestDecisao(unittest.TestCase):
    def test_sem_alvos_devolve_none(self):
        self.assertIsNone(PerseguicaoDireta().decidir(linha(), drone("DR1", "A")))

    def test_escolhe_o_mais_proximo(self):
        p = PerseguicaoDireta()
        p.conhecimento = {"IN1": "E", "IN2": "B"}
        plano = p.decidir(linha(), drone("DR1", "A"))
        self.assertEqual(plano["alvo"], "IN2")
        self.assertEqual(plano["caminho"], ["A", "B"])
        self.assertEqual(plano["custo"], 1)

    def test_velocidade_altera_custo_do_plano(self):
        a = Ambiente()
        a.adicionar_ligacao("A", "B", 3)
        p = PerseguicaoDireta()
        p.conhecimento = {"IN1": "B"}
        self.assertEqual(p.decidir(a, drone("DR1", "A", velocidade=1))["custo"], 3)
        self.assertEqual(p.decidir(a, drone("DR1", "A", velocidade=2))["custo"], 2)   # ceil(3/2)

    def test_replaneia_quando_porta_fecha(self):
        a = linha()
        a.adicionar_ligacao("B", "E", 6)         # rota longa alternativa
        p = PerseguicaoDireta()
        p.conhecimento = {"IN1": "E"}
        d = drone("DR1", "A")
        self.assertEqual(p.decidir(a, d)["caminho"], ["A", "B", "C", "D", "E"])
        a.alterar_porta("C", "D", False)
        self.assertEqual(p.decidir(a, d)["caminho"], ["A", "B", "E"])

    def test_alvo_inalcancavel_devolve_none(self):
        a = linha()
        a.alterar_porta("C", "D", False)
        p = PerseguicaoDireta()
        p.conhecimento = {"IN1": "E"}
        self.assertIsNone(p.decidir(a, drone("DR1", "A")))

    def test_ja_no_local_do_alvo(self):
        p = PerseguicaoDireta()
        p.conhecimento = {"IN1": "A"}
        plano = p.decidir(linha(), drone("DR1", "A"))
        self.assertEqual(plano["caminho"], ["A"])
        self.assertEqual(plano["custo"], 0)

    def test_todos_perseguem_o_mesmo_alvo(self):
        # Característica da estratégia de referência: sem coordenação
        p = PerseguicaoDireta()
        p.conhecimento = {"IN1": "C", "IN2": "A"}
        planos = p.decidir_todos(linha(), [drone("DR1", "B"), drone("DR2", "B")])
        self.assertEqual(planos["DR1"]["alvo"], planos["DR2"]["alvo"])


class TestBeneficioBarreiras(unittest.TestCase):
    def setUp(self):
        self.a = linha()
        self.a.adicionar_saida("E")
        self.a.adicionar_barreira("B", "C")
        self.a.adicionar_barreira("C", "D")
        self.a.adicionar_ligacao("A", "S", 7)
        self.a.adicionar_saida("S")
        self.c = CoordenacaoCooperativa()
        self.c.velocidades_detetadas["IN1"] = 1

    def avaliar(self, duracao=5, movimentos=None):
        return self.c.avaliar_barreiras(self.a, {"IN1": "A"}, duracao, movimentos)

    def test_compara_cada_fecho_sem_alterar_mapa(self):
        antes = self.a.barreiras.copy()
        resultados = self.avaliar()
        self.assertEqual([r["chegada_barreira"] for r in resultados], [1, 2])
        self.assertEqual([r["beneficio"] for r in resultados], [3, 3])
        self.assertEqual(resultados[0]["tempo_sem_barreira"], 4)
        self.assertEqual(resultados[0]["tempo_com_barreira"], 7)
        self.assertEqual(resultados[0]["saida"], "S")
        self.assertEqual(self.a.barreiras, antes)
        self.assertFalse(self.a.barreiras_temporarias)

    def test_esperar_pode_ser_mais_rapido(self):
        r = self.avaliar(3)
        self.assertEqual([b["beneficio"] for b in r], [2, 1])
        self.assertEqual(r[1]["resposta"], "esperar")
        self.assertEqual(r[1]["saida"], "E")

    def test_travessia_em_curso_e_expiracao_ao_chegar(self):
        r = self.avaliar(5, {"IN1": {"tempo_restante": 3, "destino": "A"}})
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["tempo_sem_barreira"], 7)
        self.assertEqual(r[0]["chegada_barreira"], 4)
        self.assertEqual(r[0]["beneficio"], 1)

    def test_sem_alternativa_de_evacuacao(self):
        self.a.saidas.remove("S")
        self.assertEqual(self.avaliar(), [])

    def test_velocidade_e_desvio_com_custo_igual(self):
        self.c.velocidades_detetadas["IN1"] = 2
        # A-S custa ceil(7/2) = 4, tanto como as quatro arestas de custo 1.
        self.assertEqual([r["beneficio"] for r in self.avaliar()], [0, 0])

    def test_sem_observacao_ou_sem_rota(self):
        self.c.conhecimento["IN1"] = "A"
        self.assertEqual(self.c.avaliar_barreiras(self.a, {}, 5), [])
        self.a.saidas.clear()
        self.assertEqual(self.avaliar(), [])


class TestCenario14(unittest.TestCase):
    def test_reforco_no_passo_oito(self):
        caminho = Path(__file__).resolve().parents[1] / "cenarios/14_estrategias_de_coordenacao.json"
        s = criar(caminho, "barreiras", "astar", "referencia")
        s.executar(max_passos=8)
        self.assertEqual(s.movimentos["DR2"]["destino"], "C2")
        self.assertEqual({k: (v["tipo"], v["alvo"]) for k, v in s.estrategia.planos.items()},
                         {"DR1": ("perseguir", "IN3"), "DR2": ("perseguir", "IN3"),
                          "DR3": ("intercetar", "IN3")})

    def test_sem_intercecao_e_excecao_economica(self):
        for estrategia, quantidade in [(CoordenacaoCooperativa(), 3), (CooperativaEconomica(), 1)]:
            with self.subTest(estrategia=type(estrategia).__name__):
                a = linha()
                a.adicionar_saida("E")
                equipa = [drone(f"DR{i}", "A", alcance=4) for i in range(3)]
                estrategia.atualizar_conhecimento(a, equipa, [intruso("IN1", "D")])
                planos = estrategia.decidir_todos(a, equipa, ultimo_detetado=True)
                self.assertEqual([p["tipo"] for p in planos.values() if p],
                                 ["perseguir"] * quantidade)

    def test_comparacao_do_relatorio(self):
        caminho = Path(__file__).resolve().parents[1] / "cenarios/14_estrategias_de_coordenacao.json"
        metricas = ("capturados", "fugidos", "bens_protegidos", "duracao", "custo_total")
        esperados = {
            "direta": (0, 3, 0, 12, 162),
            "cooperativa": (2, 1, 2, 12, 157.5),
            "barreiras": (3, 0, 3, 12, 157.5),
            "economica": (1, 2, 1, 12, 140),
        }
        for modo, esperado in esperados.items():
            with self.subTest(modo=modo):
                sim = criar(caminho, modo, "astar", "referencia")
                sim.executar()
                resultados = sim.resultados()
                self.assertEqual(tuple(resultados[k] for k in metricas), esperado)


if __name__ == "__main__":
    unittest.main()
