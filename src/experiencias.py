# EXPERIÊNCIAS E MÉTRICAS (Fase 5)
#
# - Hipóteses H1, H2 e H3 (secção abaixo, já fixada antes de correr).
# - Execução das experiências com repetições emparelhadas por semente.
# - Escrita de CSV, tabelas em Markdown, gráficos SVG simples e veredicto
#   de cada hipótese segundo o critério definido.
#
# Gerar o texto das hipóteses para o relatório:
#   python3 src/experiencias.py --hipoteses > relatorio/HIPOTESES.md
# Correr as experiências e escrever relatorio/RESULTADOS.md e relatorio/resultados/:
#   python3 src/experiencias.py

import argparse
import csv
import json
import math
from dataclasses import dataclass
from pathlib import Path
from statistics import mean, stdev

from coordenacao import PerseguicaoDireta, CoordenacaoCooperativa
from ambiente import Ambiente
from procura import procurar
from simulacao import Simulacao

SEMENTES = tuple(range(1, 31))   # 30 repetições; a mesma semente em todas as variantes
NIVEL_CONFIANCA = 0.95           # IC das diferenças emparelhadas (mesma semente)
RAIZ = Path(__file__).resolve().parent.parent
CENARIOS = RAIZ / "cenarios"
DESTINO = RAIZ / "relatorio" / "resultados"

ESTRATEGIAS = {"direta": PerseguicaoDireta, "cooperativa": CoordenacaoCooperativa}


@dataclass(frozen=True)
class Hipotese:
    id: str
    titulo: str
    enunciado: str
    variavel: str       # variável independente (a única que muda)
    niveis: tuple
    fixas: tuple        # variáveis controladas
    cenarios: tuple
    metricas: tuple     # a primeira é a principal
    criterio: str       # quando se considera confirmada


HIPOTESES = (
    Hipotese(
        id="H1",
        titulo="Coordenação",
        enunciado=("A coordenação cooperativa captura mais intrusos do que a "
                   "perseguição direta, sem agravar significativamente o custo."),
        variavel="estratégia",
        niveis=("direta", "cooperativa"),
        fixas=("A* com heurística de referência", "3 drones",
               "mesmos intrusos, eventos e posições iniciais por semente"),
        cenarios=("02_dinamico.json", "03_cooperacao.json"),
        metricas=("taxa_captura", "custo_total", "tempo_captura_medio"),
        criterio=("A taxa de captura média sobe pelo menos 10 pontos percentuais "
                  "(IC 95% da diferença acima de 0) e o custo total médio não "
                  "sobe mais de 10%."),
    ),
    Hipotese(
        id="H2",
        titulo="Número de drones",
        enunciado=("Mais drones aumentam a taxa de captura, mas com ganhos "
                   "decrescentes e custo crescente."),
        variavel="número de drones",
        niveis=(1, 2, 3, 4),
        fixas=("estratégia cooperativa", "A* com heurística de referência",
               "drones iguais (velocidade, bateria, custos e alcance)",
               "mesmos intrusos e eventos por semente"),
        cenarios=("02_dinamico.json",),
        metricas=("taxa_captura", "custo_total", "custo_por_captura"),
        criterio=("A taxa de captura sobe de 1 para 3 drones (IC 95% acima de 0), "
                  "o ganho de 3 para 4 é menor do que o de 1 para 2 e o custo "
                  "total médio de 4 drones é superior ao de 1."),
    ),
    Hipotese(
        id="H3",
        titulo="Heurísticas próprias",
        enunciado=("A heurística 'obstaculos' expande menos nós do que a de "
                   "referência sem perder otimalidade; a 'risco', por não ser "
                   "admissível, devolve alguns caminhos mais caros."),
        variavel="heurística do A*",
        niveis=("referencia", "obstaculos", "risco"),
        fixas=("mesmos pares origem-destino, velocidades e estados do mapa "
               "(medição isolada, fora da missão)",),
        cenarios=("02_dinamico.json",),
        metricas=("nos_explorados", "custo_do_caminho", "tempo_pesquisa_ms"),
        criterio=("'obstaculos': pelo menos 10% menos nós em média e custo igual "
                  "ao ótimo em todas as pesquisas. 'risco': pelo menos um caminho "
                  "acima do ótimo, com excesso médio de custo até 10%."),
    ),
)


# ----------------------------------------------------------------------------
# Estatística (biblioteca padrão: sem numpy/scipy)
# ----------------------------------------------------------------------------

# Valores críticos bilaterais da distribuição t de Student para 95%.
_T95 = {
    1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365,
    8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179, 13: 2.160,
    14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093,
    20: 2.086, 21: 2.080, 22: 2.074, 23: 2.069, 24: 2.064, 25: 2.060,
    26: 2.056, 27: 2.052, 28: 2.048, 29: 2.045, 30: 2.042,
    40: 2.021, 60: 2.000, 120: 1.980, 10000: 1.960,
}


def _t_critico(graus_liberdade):
    if graus_liberdade in _T95:
        return _T95[graus_liberdade]
    chaves = sorted(_T95)
    for chave in chaves:
        if graus_liberdade <= chave:
            return _T95[chave]
    return 1.960


def ic95_diferencas(valores):
    """Estatísticas de uma amostra de diferenças emparelhadas.

    Devolve média, desvio-padrão, semi-amplitude do IC 95%, limites e n.
    Com n < 2 o intervalo não é calculável (None).
    """
    valores = [v for v in valores if v is not None]
    n = len(valores)
    if n == 0:
        return {"n": 0, "media": None, "desvio": None,
                "ic_meio": None, "ic_inf": None, "ic_sup": None}
    media = mean(valores)
    if n < 2:
        return {"n": n, "media": media, "desvio": None,
                "ic_meio": None, "ic_inf": None, "ic_sup": None}
    desvio = stdev(valores)
    meio = _t_critico(n - 1) * desvio / math.sqrt(n)
    return {"n": n, "media": media, "desvio": desvio,
            "ic_meio": meio, "ic_inf": media - meio, "ic_sup": media + meio}


def resumo(valores):
    valores = [v for v in valores if v is not None]
    if not valores:
        return None
    return mean(valores)


# ----------------------------------------------------------------------------
# Corrida de simulações
# ----------------------------------------------------------------------------

def correr_simulacao(caminho, modo, algoritmo, heuristica, semente):
    estrategia = ESTRATEGIAS[modo](algoritmo, heuristica)
    sim = Simulacao.carregar(caminho, estrategia=estrategia, semente=semente)
    sim.executar()
    return sim.resultados()


def _linha_csv(ficheiro, cabecalho, linhas):
    with open(ficheiro, "w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=cabecalho)
        escritor.writeheader()
        for linha in linhas:
            escritor.writerow({k: ("" if linha.get(k) is None else linha.get(k))
                               for k in cabecalho})


def experiencia_h1():
    """H1: perseguição direta vs. coordenação cooperativa (A*, referência)."""
    h = next(x for x in HIPOTESES if x.id == "H1")
    linhas = []
    for cenario in h.cenarios:
        caminho = CENARIOS / cenario
        for semente in SEMENTES:
            for modo in ("direta", "cooperativa"):
                r = correr_simulacao(caminho, modo, "astar", "referencia", semente)
                linhas.append({
                    "hipotese": "H1", "cenario": cenario, "semente": semente,
                    "estrategia": modo, "algoritmo": "astar",
                    "heuristica": "referencia", "n_drones": r["total_drones"],
                    "taxa_captura": r["taxa_captura"], "custo_total": r["custo_total"],
                    "tempo_captura_medio": r["tempo_captura_medio"],
                    "capturados": r["capturados"], "fugidos": r["fugidos"],
                    "duracao": r["duracao"],
                })
    return linhas


def simulacoes_h2(semente):
    """As quatro missões começam com os mesmos intrusos, locais e instantes."""
    h = next(x for x in HIPOTESES if x.id == "H2")
    simulacoes = {
        n: Simulacao.carregar(CENARIOS / f"experiencias/drones_{n}.json",
                              estrategia=CoordenacaoCooperativa("astar", "referencia"))
        for n in h.niveis
    }
    comuns = set.intersection(*(s.entradas_validas() for s in simulacoes.values()))
    if not comuns:
        raise ValueError("H2 sem posições de entrada comuns às configurações.")
    base = simulacoes[h.niveis[0]]
    entradas = base.sortear_entradas(comuns, semente)
    for sim in simulacoes.values():
        if sim.intrusos.keys() != entradas.keys():
            raise ValueError("A H2 exige os mesmos intrusos em todas as configurações.")
        sim.aplicar_entradas(entradas)
    return simulacoes


def experiencia_h2():
    """H2: 1, 2, 3 e 4 drones iguais (cenários das experiências)."""
    linhas = []
    for semente in SEMENTES:
        for n, sim in simulacoes_h2(semente).items():
            cenario = f"experiencias/drones_{n}.json"
            sim.executar()
            r = sim.resultados()
            linhas.append({
                "hipotese": "H2", "cenario": cenario, "semente": semente,
                "estrategia": "cooperativa", "algoritmo": "astar",
                "heuristica": "referencia", "n_drones": n,
                "taxa_captura": r["taxa_captura"], "custo_total": r["custo_total"],
                "custo_por_captura": r["custo_por_captura"],
                "tempo_captura_medio": r["tempo_captura_medio"],
                "capturados": r["capturados"], "fugidos": r["fugidos"],
                "duracao": r["duracao"],
            })
    return linhas


def _estados_do_mapa(dados):
    """Ambientes correspondentes ao estado inicial e após cada evento."""
    estados = []
    eventos = dados.get("eventos", [])
    for prefixo in range(len(eventos) + 1):
        ambiente = Ambiente.carregar_json(CENARIOS / "02_dinamico.json")
        for evento in eventos[:prefixo]:
            if evento["tipo"] == "porta":
                ambiente.alterar_porta(evento["origem"], evento["destino"], evento["aberta"])
            elif evento["tipo"] == "recarga":
                ambiente.estacoes[evento["estacao"]]["disponivel"] = evento["disponivel"]
            else:
                ambiente.alterar_barreira(evento["origem"], evento["destino"], evento["ativa"])
        estados.append((prefixo, ambiente))
    return estados


def experiencia_h3():
    """H3: comparação isolada das heurísticas no mapa de 02_dinamico."""
    import time

    with open(CENARIOS / "02_dinamico.json", encoding="utf-8") as f:
        dados = json.load(f)

    origens = sorted(dados["mapa"]["nos"])
    destinos = sorted(set(dados["saidas"]) | {b["local"] for b in dados["bens"]})
    velocidades = (1, 2, 3)
    estados = _estados_do_mapa(dados)
    linhas = []
    heuristicas = ("referencia", "obstaculos", "risco")

    for prefixo, ambiente in estados:
        for origem in origens:
            for destino in destinos:
                if origem == destino:
                    continue
                for velocidade in velocidades:
                    otimo = procurar(ambiente, origem, destino, velocidade,
                                     "astar", "referencia")
                    if not otimo["sucesso"]:
                        continue
                    caminho_optimo = otimo["custo"]
                    for heuristica in heuristicas:
                        inicio = time.perf_counter()
                        r = procurar(ambiente, origem, destino, velocidade,
                                     "astar", heuristica)
                        ms = 1000 * (time.perf_counter() - inicio)
                        linhas.append({
                            "hipotese": "H3", "estado": prefixo,
                            "origem": origem, "destino": destino,
                            "velocidade": velocidade, "heuristica": heuristica,
                            "sucesso": r["sucesso"],
                            "nos_explorados": r["nos_explorados"],
                            "custo_do_caminho": r["custo"],
                            "custo_otimo": caminho_optimo,
                            "excesso_custo": ((r["custo"] - caminho_optimo)
                                              if r["sucesso"] else None),
                            "excesso_relativo": (((r["custo"] - caminho_optimo)
                                                  / caminho_optimo)
                                                 if r["sucesso"] and caminho_optimo
                                                 else None),
                            "tempo_pesquisa_ms": ms,
                        })
    return linhas


def experiencia_comparacao():
    """Comparações exploratórias: BFS vs. A* (e heurísticas) e perfis."""
    procura = []
    for algoritmo, heuristica in (("bfs", "referencia"), ("astar", "referencia"),
                                  ("astar", "obstaculos"), ("astar", "risco")):
        for semente in SEMENTES:
            r = correr_simulacao(CENARIOS / "02_dinamico.json", "cooperativa",
                                 algoritmo, heuristica, semente)
            procura.append({
                "algoritmo": algoritmo, "heuristica": heuristica,
                "semente": semente, "taxa_captura": r["taxa_captura"],
                "custo_total": r["custo_total"],
                "tempo_captura_medio": r["tempo_captura_medio"],
                "pesquisas": r["pesquisas"], "nos_explorados": r["nos_explorados"],
                "tempo_pesquisa_ms": r["tempo_pesquisa_ms"],
                "duracao": r["duracao"],
            })

    perfis = []
    for perfil in ("recolhedor", "oportunista"):
        cenario = f"experiencias/perfil_{perfil}.json"
        for modo in ("direta", "cooperativa"):
            for semente in SEMENTES:
                r = correr_simulacao(CENARIOS / cenario, modo, "astar",
                                     "referencia", semente)
                perfis.append({
                    "perfil": perfil, "estrategia": modo, "semente": semente,
                    "taxa_captura": r["taxa_captura"],
                    "custo_total": r["custo_total"],
                    "tempo_captura_medio": r["tempo_captura_medio"],
                    "valor_perdido": r["valor_perdido"],
                    "valor_recuperado": r["valor_recuperado"],
                    "capturados": r["capturados"], "fugidos": r["fugidos"],
                })
    return procura, perfis


# ----------------------------------------------------------------------------
# Avaliação das hipóteses
# ----------------------------------------------------------------------------

def _formata(valor, casas=3):
    if valor is None:
        return "-"
    return f"{valor:.{casas}f}"


def avaliar_h1(linhas):
    h = next(x for x in HIPOTESES if x.id == "H1")
    ada = {}
    for cenario in h.cenarios:
        ada[cenario] = {}
        for modo in ("direta", "cooperativa"):
            registos = [l for l in linhas
                        if l["cenario"] == cenario and l["estrategia"] == modo]
            ada[cenario][modo] = {s: l for s, l in zip(SEMENTES, registos)}

    def diferencas(cenario, metrica):
        if cenario == "agregado":
            difs = []
            for s in SEMENTES:
                valores = []
                for c in h.cenarios:
                    a = ada[c]["cooperativa"][s].get(metrica)
                    b = ada[c]["direta"][s].get(metrica)
                    if a is not None and b is not None:
                        valores.append(a - b)
                if valores:
                    difs.append(mean(valores))
            return difs
        return [
            ada[cenario]["cooperativa"][s][metrica] - ada[cenario]["direta"][s][metrica]
            for s in SEMENTES
            if ada[cenario]["cooperativa"][s].get(metrica) is not None
            and ada[cenario]["direta"][s].get(metrica) is not None
        ]

    def medias(cenario):
        base = h.cenarios if cenario == "agregado" else [cenario]
        resultado = {}
        for modo in ("direta", "cooperativa"):
            resultado[modo] = {}
            for metrica in ("taxa_captura", "custo_total", "tempo_captura_medio"):
                vals = [l[metrica] for c in base for l in linhas
                        if l["cenario"] == c and l["estrategia"] == modo]
                resultado[modo][metrica] = resumo(vals)
        return resultado

    blocos = {}
    for cenario in list(h.cenarios) + ["agregado"]:
        blocos[cenario] = {
            "taxa": ic95_diferencas(diferencas(cenario, "taxa_captura")),
            "custo": ic95_diferencas(diferencas(cenario, "custo_total")),
            "tempo": ic95_diferencas(diferencas(cenario, "tempo_captura_medio")),
            "medias": medias(cenario),
        }

    principal = blocos["agregado"]
    taxa = principal["taxa"]
    custo_dif = principal["custo"]
    custo_direta = principal["medias"]["direta"]["custo_total"]
    custo_coop = principal["medias"]["cooperativa"]["custo_total"]
    variacao_custo = (custo_coop - custo_direta) / custo_direta if custo_direta else None

    cond_taxa = (taxa["media"] is not None and taxa["media"] >= 0.10
                 and taxa["ic_inf"] is not None and taxa["ic_inf"] > 0)
    cond_custo = variacao_custo is not None and variacao_custo <= 0.10

    if cond_taxa and cond_custo:
        veredicto = "CONFIRMADA"
    elif taxa["ic_inf"] is not None and taxa["ic_inf"] <= 0 < taxa["ic_sup"]:
        veredicto = "INCONCLUSIVA"
    else:
        veredicto = "REFUTADA"

    return {"blocos": blocos, "variacao_custo": variacao_custo,
            "cond_taxa": cond_taxa, "cond_custo": cond_custo,
            "veredicto": veredicto}


def avaliar_h2(linhas):
    h = next(x for x in HIPOTESES if x.id == "H2")
    por_n = {}
    for n in h.niveis:
        registos = [l for l in linhas if l["n_drones"] == n]
        por_n[n] = {s: l for s, l in zip(SEMENTES, registos)}

    def difs(n1, n2, metrica):
        return [
            por_n[n2][s][metrica] - por_n[n1][s][metrica]
            for s in SEMENTES
            if por_n[n2][s].get(metrica) is not None
            and por_n[n1][s].get(metrica) is not None
        ]

    medias = {}
    for n in h.niveis:
        medias[n] = {
            metrica: resumo([l[metrica] for l in linhas if l["n_drones"] == n])
            for metrica in ("taxa_captura", "custo_total", "custo_por_captura")
        }

    d13 = ic95_diferencas(difs(1, 3, "taxa_captura"))
    d12 = difs(1, 2, "taxa_captura")
    d34 = difs(3, 4, "taxa_captura")
    ganho_12 = mean(d12)
    ganho_34 = mean(d34)

    cond_subida = d13["media"] is not None and d13["media"] > 0 \
        and d13["ic_inf"] is not None and d13["ic_inf"] > 0
    cond_ganhos = ganho_34 < ganho_12
    cond_custo = medias[4]["custo_total"] > medias[1]["custo_total"]

    if cond_subida and cond_ganhos and cond_custo:
        veredicto = "CONFIRMADA"
    elif d13["ic_inf"] is not None and d13["ic_inf"] <= 0 < d13["ic_sup"]:
        veredicto = "INCONCLUSIVA"
    else:
        veredicto = "REFUTADA"

    return {"medias": medias, "d13": d13, "ganho_12": ganho_12,
            "ganho_34": ganho_34, "cond_subida": cond_subida,
            "cond_ganhos": cond_ganhos, "cond_custo": cond_custo,
            "veredicto": veredicto}


def avaliar_h3(linhas):
    por_h = {}
    for heuristica in ("referencia", "obstaculos", "risco"):
        por_h[heuristica] = [l for l in linhas if l["heuristica"] == heuristica]

    total = {k: len(v) for k, v in por_h.items()}
    medias_nos = {k: mean(l["nos_explorados"] for l in v) for k, v in por_h.items()}
    medias_custo = {k: mean(l["custo_do_caminho"] for l in v if l["sucesso"])
                    for k, v in por_h.items()}
    medias_ms = {k: mean(l["tempo_pesquisa_ms"] for l in v) for k, v in por_h.items()}

    reducao_nos = 1 - medias_nos["obstaculos"] / medias_nos["referencia"]
    obst_pior = sum(
        1 for l in por_h["obstaculos"]
        if not l["sucesso"] or l["custo_do_caminho"] != l["custo_otimo"]
    )
    risque_pior = sum(1 for l in por_h["risco"] if l["excesso_custo"] and l["excesso_custo"] > 0)
    excesso_rel = [l["excesso_relativo"] for l in por_h["risco"]
                   if l["excesso_relativo"] is not None]
    excesso_medio = mean(excesso_rel) if excesso_rel else 0.0

    cond_obst = reducao_nos >= 0.10 and obst_pior == 0
    cond_risco = risque_pior >= 1 and excesso_medio <= 0.10

    if cond_obst and cond_risco:
        veredicto = "CONFIRMADA"
    else:
        veredicto = "REFUTADA"

    return {
        "total": total, "medias_nos": medias_nos, "medias_custo": medias_custo,
        "medias_ms": medias_ms, "reducao_nos": reducao_nos,
        "obst_pior": obst_pior, "risco_pior": risque_pior,
        "excesso_medio": excesso_medio, "cond_obst": cond_obst,
        "cond_risco": cond_risco, "veredicto": veredicto,
    }


# ----------------------------------------------------------------------------
# Gráficos SVG simples (sem dependências externas)
# ----------------------------------------------------------------------------

def grafico_barras(caminho, titulo, grupos, series, valores, unidade=""):
    """Gráfico de barras agrupadas em SVG.

    grupos: lista de rótulos do eixo X;
    series: lista de nomes de série;
    valores[serie][grupo] -> número (ou None).
    """
    largura, altura = 640, 320
    esq, dir_, topo, fundo = 60, 20, 45, 55
    area_l = largura - esq - dir_
    area_a = altura - topo - fundo
    maximo = max((v for linha in valores.values() for v in linha if v is not None),
                 default=1) or 1
    maximo *= 1.1

    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{largura}" height="{altura}" '
        f'viewBox="0 0 {largura} {altura}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{largura / 2}" y="25" text-anchor="middle" '
        f'font-family="sans-serif" font-size="15" font-weight="bold">{titulo}</text>',
        f'<line x1="{esq}" y1="{topo + area_a}" x2="{esq + area_l}" '
        f'y2="{topo + area_a}" stroke="#333"/>',
        f'<line x1="{esq}" y1="{topo}" x2="{esq}" y2="{topo + area_a}" stroke="#333"/>',
    ]
    for i in range(5):
        val = maximo * i / 4
        y = topo + area_a - area_a * i / 4
        partes.append(f'<line x1="{esq}" y1="{y:.1f}" x2="{esq + area_l}" '
                      f'y2="{y:.1f}" stroke="#e5e5e5"/>')
        partes.append(f'<text x="{esq - 8}" y="{y + 4:.1f}" text-anchor="end" '
                      f'font-family="sans-serif" font-size="10" fill="#555">'
                      f'{val:.2f}</text>')

    cores = ["#4e79a7", "#f28e2b", "#59a14f", "#e15759"]
    largura_grupo = area_l / len(grupos)
    largura_barra = min(45, (largura_grupo * 0.8) / len(series))
    for gi, grupo in enumerate(grupos):
        base_x = esq + gi * largura_grupo + (largura_grupo - largura_barra * len(series)) / 2
        for si, serie in enumerate(series):
            valor = valores[serie][gi]
            if valor is None:
                continue
            h = area_a * valor / maximo
            x = base_x + si * largura_barra
            y = topo + area_a - h
            cor = cores[si % len(cores)]
            partes.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{largura_barra - 2:.1f}" '
                          f'height="{h:.1f}" fill="{cor}"/>')
            partes.append(f'<text x="{x + (largura_barra - 2) / 2:.1f}" y="{y - 4:.1f}" '
                          f'text-anchor="middle" font-family="sans-serif" font-size="9">'
                          f'{valor:.2f}{unidade}</text>')
        partes.append(f'<text x="{esq + (gi + 0.5) * largura_grupo:.1f}" '
                      f'y="{topo + area_a + 18}" text-anchor="middle" '
                      f'font-family="sans-serif" font-size="11">{grupo}</text>')

    for si, serie in enumerate(series):
        x = esq + si * 140
        y = altura - 15
        partes.append(f'<rect x="{x}" y="{y - 10}" width="12" height="12" '
                      f'fill="{cores[si % len(cores)]}"/>')
        partes.append(f'<text x="{x + 16}" y="{y}" font-family="sans-serif" '
                      f'font-size="11">{serie}</text>')

    partes.append("</svg>")
    Path(caminho).write_text("\n".join(partes), encoding="utf-8")


# ----------------------------------------------------------------------------
# Relatório de resultados
# ----------------------------------------------------------------------------

def _tabela(cabecalho, linhas):
    out = ["| " + " | ".join(cabecalho) + " |",
           "|" + "|".join("---" for _ in cabecalho) + "|"]
    for linha in linhas:
        out.append("| " + " | ".join(str(c) for c in linha) + " |")
    return "\n".join(out)


def _variacao(diferenca, unidade="%", escala=100):
    """Descreve uma diferença relativa ou uma diferença entre duas taxas."""
    if diferenca is None:
        return "não pôde ser comparado"
    if diferenca == 0:
        return "manteve-se"
    verbo = "aumentou" if diferenca > 0 else "diminuiu"
    valor = abs(escala * diferenca)
    numero = f"{valor:.1f}" if valor >= 0.05 else "menos de 0,1"
    return f"{verbo} {numero.replace('.', ',')}{unidade}"


def _criterios(avaliacao, nomes):
    faltam = [nome for chave, nome in nomes.items() if not avaliacao[chave]]
    if not faltam:
        return "Todos os critérios foram cumpridos."
    if len(faltam) == 1:
        return f"O critério de {faltam[0]} não foi cumprido."
    return "Não foram cumpridos os critérios de " + ", ".join(faltam[:-1]) + " e " + faltam[-1] + "."


def conclusao_h1(a):
    taxa = a["blocos"]["agregado"]["taxa"]
    captura = _variacao(taxa["media"], " pontos percentuais") if taxa["media"] is not None else "não pôde ser comparada"
    custo = _variacao(a["variacao_custo"])
    criterios = _criterios(a, {"cond_taxa": "ganho de captura", "cond_custo": "limite de custo"})
    if a["veredicto"] == "INCONCLUSIVA":
        criterios = "O intervalo de confiança de 95% da diferença de captura inclui zero. " + criterios
    return (f"**H1 — {a['veredicto']}**. Na comparação agregada com a perseguição direta, "
            f"a taxa de captura da cooperativa {captura} e o custo médio {custo}. {criterios}")


def conclusao_h2(a):
    subida = _variacao(a["d13"]["media"], " pontos percentuais")
    ganho_12 = _variacao(a["ganho_12"], " pontos percentuais")
    ganho_34 = _variacao(a["ganho_34"], " pontos percentuais")
    custo = _variacao(a["medias"][4]["custo_total"] - a["medias"][1]["custo_total"], " unidades", escala=1)
    criterios = _criterios(a, {"cond_subida": "subida de 1 para 3 drones",
                                "cond_ganhos": "ganhos decrescentes", "cond_custo": "aumento do custo"})
    return (f"**H2 — {a['veredicto']}**. De 1 para 3 drones, a taxa de captura {subida}. "
            f"De 1 para 2 {ganho_12} e de 3 para 4 {ganho_34}. "
            f"O custo médio de 1 para 4 drones {custo}. {criterios}")


def conclusao_h3(a):
    nos = _variacao(-a["reducao_nos"])
    excesso = f"{100 * a['excesso_medio']:.1f}".replace(".", ",")
    criterios = _criterios(a, {"cond_obst": "desempenho da heurística de obstáculos",
                                "cond_risco": "desempenho da heurística de risco"})
    return (f"**H3 — {a['veredicto']}**. Com a heurística de obstáculos, o número médio de nós "
            f"explorados {nos} face à referência (meta de redução de 10%). O custo ótimo foi atingido em "
            f"{a['total']['obstaculos'] - a['obst_pior']} de {a['total']['obstaculos']} pesquisas. "
            f"Com a heurística de risco, {a['risco_pior']} de {a['total']['risco']} pesquisas "
            f"excederam o custo ótimo. O excesso médio no conjunto foi de {excesso}%. {criterios}")


def escrever_resultados(r1, r2, r3, destino, caminho_relatorio,
                        comparacao_procura=(), comparacao_perfis=()):
    destino.mkdir(parents=True, exist_ok=True)

    # CSVs
    if comparacao_procura:
        _linha_csv(destino / "comparacao_procura.csv",
                   ["algoritmo", "heuristica", "semente", "taxa_captura",
                    "custo_total", "tempo_captura_medio", "pesquisas",
                    "nos_explorados", "tempo_pesquisa_ms", "duracao"],
                   comparacao_procura)
    if comparacao_perfis:
        _linha_csv(destino / "comparacao_perfis.csv",
                   ["perfil", "estrategia", "semente", "taxa_captura",
                    "custo_total", "tempo_captura_medio", "valor_perdido",
                    "valor_recuperado", "capturados", "fugidos"],
                   comparacao_perfis)
    _linha_csv(destino / "h1.csv",
               ["hipotese", "cenario", "semente", "estrategia", "algoritmo",
                "heuristica", "n_drones", "taxa_captura", "custo_total",
                "tempo_captura_medio", "capturados", "fugidos", "duracao"], r1)
    _linha_csv(destino / "h2.csv",
               ["hipotese", "cenario", "semente", "estrategia", "algoritmo",
                "heuristica", "n_drones", "taxa_captura", "custo_total",
                "custo_por_captura", "tempo_captura_medio", "capturados",
                "fugidos", "duracao"], r2)
    _linha_csv(destino / "h3.csv",
               ["hipotese", "estado", "origem", "destino", "velocidade",
                "heuristica", "sucesso", "nos_explorados", "custo_do_caminho",
                "custo_otimo", "excesso_custo", "excesso_relativo",
                "tempo_pesquisa_ms"], r3)

    # Gráficos
    h1 = next(x for x in HIPOTESES if x.id == "H1")
    nomes = list(h1.cenarios) + ["agregado"]
    a1 = avaliar_h1(r1)
    valores_taxa = {
        "direta": [a1["blocos"][c]["medias"]["direta"]["taxa_captura"] for c in nomes],
        "cooperativa": [a1["blocos"][c]["medias"]["cooperativa"]["taxa_captura"] for c in nomes],
    }
    valor_custo = {
        "direta": [a1["blocos"][c]["medias"]["direta"]["custo_total"] for c in nomes],
        "cooperativa": [a1["blocos"][c]["medias"]["cooperativa"]["custo_total"] for c in nomes],
    }
    # Usa os cenários reais (sem agregado) nos gráficos
    grupos1 = [c.replace(".json", "") for c in h1.cenarios]
    grafico_barras(destino / "h1_taxa_captura.svg",
                   "H1 — Taxa de captura média (IC 95% nas tabelas)",
                   grupos1, ["direta", "cooperativa"],
                   {"direta": valores_taxa["direta"][:len(grupos1)],
                    "cooperativa": valores_taxa["cooperativa"][:len(grupos1)]})
    grafico_barras(destino / "h1_custo_total.svg",
                   "H1 — Custo total médio",
                   grupos1, ["direta", "cooperativa"],
                   {"direta": valor_custo["direta"][:len(grupos1)],
                    "cooperativa": valor_custo["cooperativa"][:len(grupos1)]})

    h2 = next(x for x in HIPOTESES if x.id == "H2")
    a2 = avaliar_h2(r2)
    grafico_barras(destino / "h2_taxa_captura.svg",
                   "H2 — Taxa de captura média por número de drones",
                   [str(n) for n in h2.niveis], ["cooperativa"],
                   {"cooperativa": [a2["medias"][n]["taxa_captura"] for n in h2.niveis]})
    grafico_barras(destino / "h2_custo_total.svg",
                   "H2 — Custo total médio por número de drones",
                   [str(n) for n in h2.niveis], ["cooperativa"],
                   {"cooperativa": [a2["medias"][n]["custo_total"] for n in h2.niveis]})

    a3 = avaliar_h3(r3)

    # Markdown
    linhas = [
        "# Resultados das experiências",
        "",
        f"Repetições por configuração: {len(SEMENTES)} sementes (1 a {max(SEMENTES)}). "
        "As diferenças são emparelhadas pela mesma semente e o intervalo de "
        "confiança é de 95% (t de Student). Dados brutos em `relatorio/resultados/`.",
        "",
        "## H1 — Coordenação (direta vs. cooperativa)",
        "",
        "Cenários: " + ", ".join(h1.cenarios) + ". Procura: A* com heurística de referência.",
        "",
        _tabela(
            ["cenário", "taxa direta", "taxa coop.", "Δ taxa (IC 95%)",
             "custo direta", "custo coop.", "Δ custo (IC 95%)",
             "Δ tempo captura (IC 95%)"],
            [[c,
              _formata(a1["blocos"][c]["medias"]["direta"]["taxa_captura"]),
              _formata(a1["blocos"][c]["medias"]["cooperativa"]["taxa_captura"]),
              f'{_formata(a1["blocos"][c]["taxa"]["media"])} '
              f'[{_formata(a1["blocos"][c]["taxa"]["ic_inf"])}, '
              f'{_formata(a1["blocos"][c]["taxa"]["ic_sup"])}]',
              _formata(a1["blocos"][c]["medias"]["direta"]["custo_total"], 1),
              _formata(a1["blocos"][c]["medias"]["cooperativa"]["custo_total"], 1),
              f'{_formata(a1["blocos"][c]["custo"]["media"], 2)} '
              f'[{_formata(a1["blocos"][c]["custo"]["ic_inf"], 2)}, '
              f'{_formata(a1["blocos"][c]["custo"]["ic_sup"], 2)}]',
              f'{_formata(a1["blocos"][c]["tempo"]["media"], 2)} '
              f'[{_formata(a1["blocos"][c]["tempo"]["ic_inf"], 2)}, '
              f'{_formata(a1["blocos"][c]["tempo"]["ic_sup"], 2)}]']
             for c in nomes]),
        "",
        f"- O custo médio agregado "
        f"{_variacao(a1['variacao_custo'])}.",
        f"- Critério taxa: {'cumprido' if a1['cond_taxa'] else 'não cumprido'}; "
        f"critério custo: {'cumprido' if a1['cond_custo'] else 'não cumprido'}.",
        f"- **Veredicto H1: {a1['veredicto']}**",
        "",
        "![H1 taxa de captura](resultados/h1_taxa_captura.svg)",
        "",
        "![H1 custo total](resultados/h1_custo_total.svg)",
        "",
        "## H2 — Número de drones",
        "",
        "Estratégia cooperativa, A* com heurística de referência, cenário base com "
        "drones iguais (1 a 4).",
        "",
        _tabela(
            ["drones", "taxa captura", "custo total", "custo por captura"],
            [[n,
              _formata(a2["medias"][n]["taxa_captura"]),
              _formata(a2["medias"][n]["custo_total"], 1),
              _formata(a2["medias"][n]["custo_por_captura"], 1)]
             for n in h2.niveis]),
        "",
        f"- Δ taxa 1→3: {_formata(a2['d13']['media'])} "
        f"[{_formata(a2['d13']['ic_inf'])}, {_formata(a2['d13']['ic_sup'])}]",
        f"- Ganho 1→2: {_formata(a2['ganho_12'])}; ganho 3→4: "
        f"{_formata(a2['ganho_34'])}",
        f"- Critérios: subida 1→3 {'cumprido' if a2['cond_subida'] else 'não cumprido'}; "
        f"ganhos decrescentes {'cumprido' if a2['cond_ganhos'] else 'não cumprido'}; "
        f"custo 4 > 1 {'cumprido' if a2['cond_custo'] else 'não cumprido'}.",
        f"- **Veredicto H2: {a2['veredicto']}**",
        "",
        "![H2 taxa de captura](resultados/h2_taxa_captura.svg)",
        "",
        "![H2 custo total](resultados/h2_custo_total.svg)",
        "",
        "## H3 — Heurísticas próprias",
        "",
        "Medição isolada no mapa de `02_dinamico.json`: todos os estados do mapa "
        "(inicial e após cada evento), todos os pares origem-destino (saídas e locais "
        "de bens) e velocidades 1, 2 e 3.",
        "",
        _tabela(
            ["heurística", "pesquisas", "nós explorados (média)",
             "custo caminho (média)", "tempo ms (média)"],
            [[k, a3["total"][k], _formata(a3["medias_nos"][k], 1),
              _formata(a3["medias_custo"][k], 2), _formata(a3["medias_ms"][k], 3)]
             for k in ("referencia", "obstaculos", "risco")]),
        "",
        f"- `obstaculos`: o número médio de nós {_variacao(-a3['reducao_nos'])}. "
        f"Pesquisas sem custo ótimo = {a3['obst_pior']}.",
        f"- `risco`: pesquisas com caminho acima do ótimo = {a3['risco_pior']}; "
        f"excesso médio de custo = {_formata(100 * a3['excesso_medio'], 1)}%.",
        f"- Critérios: obstáculos {'cumprido' if a3['cond_obst'] else 'não cumprido'}; "
        f"risco {'cumprido' if a3['cond_risco'] else 'não cumprido'}.",
        f"- **Veredicto H3: {a3['veredicto']}**",
        "",
    ]

    if comparacao_procura:
        linhas += [
            "## Comparação exploratória — BFS vs. A* e heurísticas",
            "",
            "Cenário `02_dinamico.json`, estratégia cooperativa, 30 sementes.",
            "",
        ]
        tabela = []
        for algoritmo, heuristica in (("bfs", "referencia"), ("astar", "referencia"),
                                      ("astar", "obstaculos"), ("astar", "risco")):
            registos = [l for l in comparacao_procura
                        if l["algoritmo"] == algoritmo
                        and l["heuristica"] == heuristica]
            nome = "BFS" if algoritmo == "bfs" else f"A* {heuristica}"
            tabela.append([
                nome,
                _formata(resumo([l["taxa_captura"] for l in registos])),
                _formata(resumo([l["custo_total"] for l in registos]), 1),
                _formata(resumo([l["pesquisas"] for l in registos]), 1),
                _formata(resumo([l["nos_explorados"] for l in registos]), 1),
                _formata(resumo([l["tempo_pesquisa_ms"] for l in registos]), 2),
            ])
        linhas += [_tabela(["procura", "taxa captura", "custo total",
                            "pesquisas (média)", "nós explorados (média)",
                            "tempo pesquisa ms"], tabela), ""]

    if comparacao_perfis:
        linhas += [
            "## Comparação exploratória — perfis de intrusos",
            "",
            "Cenários `perfil_recolhedor.json` e `perfil_oportunista.json`, "
            "A* com heurística de referência, 30 sementes.",
            "",
        ]
        tabela = []
        for perfil in ("recolhedor", "oportunista"):
            for modo in ("direta", "cooperativa"):
                registos = [l for l in comparacao_perfis
                            if l["perfil"] == perfil and l["estrategia"] == modo]
                tabela.append([
                    perfil, modo,
                    _formata(resumo([l["taxa_captura"] for l in registos])),
                    _formata(resumo([l["custo_total"] for l in registos]), 1),
                    _formata(resumo([l["valor_perdido"] for l in registos]), 1),
                    _formata(resumo([l["valor_recuperado"] for l in registos]), 1),
                ])
        linhas += [_tabela(["perfil", "estratégia", "taxa captura", "custo total",
                            "valor perdido", "valor recuperado"], tabela), ""]

    linhas += [
        "## Leitura dos resultados",
        "",
        conclusao_h1(a1),
        "",
        conclusao_h2(a2),
        "",
        conclusao_h3(a3),
        "",
        "Os veredictos seguem os critérios definidos em `HIPOTESES.md`.",
        "",
    ]
    Path(caminho_relatorio).write_text("\n".join(linhas), encoding="utf-8")


# ----------------------------------------------------------------------------
# Entrada de linha de comandos
# ----------------------------------------------------------------------------

def para_markdown():
    linhas = [
        "# Hipóteses de investigação",
        "",
        f"Cada configuração é repetida com {len(SEMENTES)} sementes, iguais entre "
        f"variantes. As diferenças são emparelhadas, com intervalo de confiança "
        f"de {NIVEL_CONFIANCA:.0%}. Se o critério não for cumprido, a hipótese é "
        "refutada ou declarada inconclusiva (quando o intervalo não permite decidir).",
    ]
    for h in HIPOTESES:
        linhas += [
            "",
            f"## {h.id}. {h.titulo}",
            "",
            h.enunciado,
            "",
            f"- Variável independente: {h.variavel} "
            f"({', '.join(str(n) for n in h.niveis)})",
            f"- Variáveis controladas: {'; '.join(h.fixas)}",
            f"- Cenários: {', '.join(h.cenarios)}",
            f"- Métricas: {', '.join(h.metricas)}",
            f"- Critério: {h.criterio}",
        ]
    return "\n".join(linhas)


def main():
    p = argparse.ArgumentParser(description="Experiências da Fase 5")
    p.add_argument("--hipoteses", action="store_true",
                   help="imprime apenas o texto das hipóteses em Markdown")
    p.add_argument("--destino", default=str(DESTINO),
                   help="pasta onde guardar os CSV e gráficos")
    args = p.parse_args()

    if args.hipoteses:
        print(para_markdown())
        return

    print("A correr H1 (coordenação)...")
    r1 = experiencia_h1()
    print("A correr H2 (número de drones)...")
    r2 = experiencia_h2()
    print("A correr H3 (heurísticas)...")
    r3 = experiencia_h3()
    print("A correr comparações exploratórias (BFS vs. A*, perfis)...")
    comparacao_procura, comparacao_perfis = experiencia_comparacao()

    destino = Path(args.destino)
    relatorio = RAIZ / "relatorio" / "RESULTADOS.md"
    escrever_resultados(r1, r2, r3, destino, relatorio,
                        comparacao_procura, comparacao_perfis)

    a1 = avaliar_h1(r1)
    a2 = avaliar_h2(r2)
    a3 = avaliar_h3(r3)
    print(f"H1: {a1['veredicto']}")
    print(f"H2: {a2['veredicto']}")
    print(f"H3: {a3['veredicto']}")
    print(f"Resultados escritos em {destino} e {relatorio}")


if __name__ == "__main__":
    main()
