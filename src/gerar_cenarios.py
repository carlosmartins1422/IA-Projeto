# GERADOR DOS CENÁRIOS DAS EXPERIÊNCIAS (Fase 5, ponto 2)
# Usa o mapa de cenarios/02_dinamico.json e escreve em cenarios/experiencias/.
# Cada variante muda UM fator em relação ao nível médio.
# Correr a partir da pasta do projeto:   python3 src/gerar_cenarios.py

import copy
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BASE = RAIZ / "cenarios" / "02_dinamico.json"
DESTINO = RAIZ / "cenarios" / "experiencias"

DISPERSOS = ("B2", "E2", "B5", "E5")
CONCENTRADOS = ("D3", "D3", "D3", "D3")
VALORES = {"C3": 120, "C4": 180, "D3": 150, "D4": 200, "C5": 160, "D2": 140}
BENS_MEDIO = ("C3", "C4", "D3", "D4")

# (posição, velocidade, perfil, instante de entrada)
INTRUSOS_MEDIO = (("A1", 1, "recolhedor", 0), ("F6", 2, "oportunista", 0))
INTRUSOS_DIFICIL = (("A1", 2, "recolhedor", 0), ("F6", 2, "oportunista", 0),
                    ("A3", 2, "recolhedor", 10))


def drones(posicoes, velocidade=2):
    # Drones iguais entre si, para que só o número/posição/velocidade variem
    return [{"id": f"DR{n}", "posicao": p, "velocidade": velocidade,
             "energia_atual": 100, "energia_max": 100,
             "consumo_movimento": 2, "consumo_parado": 0.5, "taxa_recarga": 10,
             "custo_ativacao": 5, "custo_voo": 2, "custo_parado": 0.5,
             "custo_recarga": 1, "alcance_deteccao": 2}
            for n, p in enumerate(posicoes, 1)]


def intrusos(lista):
    return [{"id": f"IN{n}", "posicao": p, "velocidade": v, "perfil": perfil,
             "tempo_entrada": t}
            for n, (p, v, perfil, t) in enumerate(lista, 1)]


def bens(locais):
    return [{"id": f"BEM{n}", "local": local, "valor": VALORES[local]}
            for n, local in enumerate(locais, 1)]


def gerar_eventos(base, intervalo):
    # Um evento a cada 'intervalo' passos (de t=4 a t=60), alternando o estado de cada
    # ligação à vez, para que todos os eventos mudem de facto o mapa
    ligacoes = [("porta", "aberta", dict(p)) for p in base["portas"]]
    ligacoes += [("barreira", "ativa", dict(b)) for b in base["barreiras"]]
    eventos = []
    for i, tempo in enumerate(range(4, 61, intervalo)):
        tipo, campo, ligacao = ligacoes[i % len(ligacoes)]
        ligacao[campo] = not ligacao[campo]
        eventos.append({"tempo": tempo, "tipo": tipo, "origem": ligacao["origem"],
                        "destino": ligacao["destino"], campo: ligacao[campo]})
    return eventos


def cenario(base, nome, nivel, descricao, d=None, i=None, b=None, eventos=None):
    c = copy.deepcopy(base)
    c.update(_descricao=descricao, id=nome, nivel=nivel)
    c["drones"] = d if d is not None else drones(DISPERSOS[:3])
    c["intrusos"] = i if i is not None else intrusos(INTRUSOS_MEDIO)
    c["bens"] = b if b is not None else bens(BENS_MEDIO)
    c["eventos"] = eventos if eventos is not None else gerar_eventos(base, 8)
    return c


def todos(base):
    alta = gerar_eventos(base, 4)
    lista = [
        cenario(base, "nivel_facil", "facil", "3 drones, 1 intruso lento, 2 bens, mapa sem eventos",
                i=intrusos(INTRUSOS_MEDIO[:1]), b=bens(("C4", "D4")), eventos=[]),
        cenario(base, "nivel_medio", "medio", "Referência: 3 drones, 2 intrusos, 4 bens, um evento a cada 8 passos"),
        cenario(base, "nivel_dificil", "dificil", "2 drones, 3 intrusos rápidos, muitos eventos",
                d=drones(DISPERSOS[:2]), i=intrusos(INTRUSOS_DIFICIL), eventos=alta),
    ]

    def variante(nome, descricao, **mudancas):
        lista.append(cenario(base, nome, "medio", descricao, **mudancas))

    for n in (1, 2, 3, 4):
        variante(f"drones_{n}", f"Número de drones: {n}", d=drones(DISPERSOS[:n]))
    variante("distribuicao_concentrada", "3 drones no mesmo nó", d=drones(CONCENTRADOS[:3]))
    for perfil in ("recolhedor", "oportunista"):
        variante(f"perfil_{perfil}", f"Todos os intrusos com perfil {perfil}",
                 i=intrusos([(p, v, perfil, t) for p, v, _, t in INTRUSOS_MEDIO]))
    variante("bens_poucos", "2 bens", b=bens(("C4", "D4")))
    variante("bens_muitos", "6 bens", b=bens(tuple(VALORES)))
    for v in (1, 3):
        variante(f"vel_drones_{v}", f"Drones com velocidade {v}", d=drones(DISPERSOS[:3], v))
    for v in (1, 3):
        variante(f"vel_intrusos_{v}", f"Intrusos com velocidade {v}",
                 i=intrusos([(p, v, perfil, t) for p, _, perfil, t in INTRUSOS_MEDIO]))
    variante("dinamica_nula", "Mapa sem eventos", eventos=[])
    variante("dinamica_alta", "Um evento a cada 4 passos", eventos=alta)
    return lista


def validar(c):
    nos = set(c["mapa"]["nos"])
    ocupados = {d["posicao"] for d in c["drones"]}
    for agente in c["drones"] + c["intrusos"]:
        assert agente["posicao"] in nos, (c["id"], agente["id"], "nó inexistente")
    for i in c["intrusos"]:
        assert i["posicao"] not in ocupados, (c["id"], i["id"], "começa junto a um drone")
        assert i["posicao"] not in c["saidas"], (c["id"], i["id"], "começa numa saída")
    # Com o estado inicial, todos os nós têm de conseguir chegar a uma saída
    fechadas = {frozenset((p["origem"], p["destino"])) for p in c["portas"] if not p["aberta"]}
    fechadas |= {frozenset((b["origem"], b["destino"])) for b in c["barreiras"] if b["ativa"]}
    alcancados, por_ver = set(c["saidas"]), list(c["saidas"])
    while por_ver:
        no = por_ver.pop()
        for a in c["mapa"]["arestas"]:
            par = (a["origem"], a["destino"])
            if no in par and frozenset(par) not in fechadas:
                outro = par[1] if par[0] == no else par[0]
                if outro not in alcancados:
                    alcancados.add(outro)
                    por_ver.append(outro)
    assert alcancados == nos, (c["id"], "sem rota de evacuação", sorted(nos - alcancados))


def main():
    base = json.loads(BASE.read_text(encoding="utf-8"))
    DESTINO.mkdir(exist_ok=True)
    cenarios = todos(base)
    for c in cenarios:
        validar(c)
        texto = json.dumps(c, ensure_ascii=False, indent=2)
        (DESTINO / f"{c['id']}.json").write_text(texto, encoding="utf-8")
    print(f"{len(cenarios)} cenários escritos em {DESTINO}")


if __name__ == "__main__":
    main()