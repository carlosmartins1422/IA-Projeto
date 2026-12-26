import argparse
from coordenacao import PerseguicaoDireta, CoordenacaoCooperativa
from simulacao import Simulacao

ESTRATEGIAS = {"direta": PerseguicaoDireta, "cooperativa": CoordenacaoCooperativa}
HEURISTICAS = ("referencia", "obstaculos", "risco")

def mostrar_resultados(r):
    def texto(valor, formato="{:.1f}"):
        return "-" if valor is None else formato.format(valor)

    print("\n--- Resultados da missão ---\n\n")
    print(f"Resultado: {r['resultado']}   (duração: {r['duracao']} passos)")
    print(f"Intrusos: {r['total_intrusos']}   capturados: {r['capturados']}   "
          f"fugidos: {r['fugidos']}   não resolvidos: {r['nao_resolvidos']}   "
          f"taxa de captura: {texto(r['taxa_captura'], '{:.0%}')}")
    print(f"Tempo médio de captura: {texto(r['tempo_captura_medio'])}   "
          f"tempo médio até deteção: {texto(r['tempo_detecao_medio'])}")
    print(f"Valor dos bens: perdido {r['valor_perdido']}   recuperado {r['valor_recuperado']}   "
          f"em posse {r['valor_em_posse']}   nunca recolhido {r['valor_nunca_recolhido']}")

    for id_intruso, d in r["intrusos"].items():
        print(f"  {id_intruso}: {d['estado']}"
              f" | resolvido ao fim de {texto(d['tempo_ate_resolver'], '{}')} passos"
              f" | detetado ao fim de {texto(d['tempo_ate_detecao'], '{}')}"
              f" | capturado por {texto(d['capturado_por'], '{}')}"
              f" | bens {d['bens']} (valor {d['valor_bens']})")
        
        print(f"\nDrones: usados {r['drones_usados']}/{r['total_drones']}   "
          f"custo total {r['custo_total']:.1f}   "
          f"custo por captura {texto(r['custo_por_captura'])}   "
          f"recargas {r['recargas']}   falhas de energia {r['falhas_energia']}")
    for id_drone, d in r["drones"].items():
        print(f"  {id_drone}: {d['estado']}"
              f" | energia {d['energia_final']:.1f}/{d['energia_max']}"
              f" | em movimento {d['passos_movimento']} | parado {d['passos_parado']}"
              f" | recargas {d['recargas']} | custo {d['custo']:.1f}")
        
    print("\n\n")



def criar(caminho, modo, algoritmo, heuristica, semente=None):
    estrategia = ESTRATEGIAS[modo](algoritmo, heuristica)
    return Simulacao.carregar(caminho, estrategia=estrategia, semente=semente)


def comparar(caminho, semente=None):
    # O BFS não usa heurística, por isso só aparece uma vez por estratégia
    procuras = [("bfs", "referencia")] + [("astar", h) for h in HEURISTICAS]
    print(f"{'estratégia':<12}{'procura':<18}{'capt':>5}{'fug':>5}{'t':>5}"
          f"{'custo':>8}{'drones':>8}{'pesq':>6}{'nós':>6}{'ms':>8}")
    for modo in ESTRATEGIAS:
        for algoritmo, heuristica in procuras:
            sim = criar(caminho, modo, algoritmo, heuristica, semente)
            sim.executar()
            r = sim.resultados()
            nome = "bfs" if algoritmo == "bfs" else f"A* {heuristica}"
            print(f"{modo:<12}{nome:<18}{r['capturados']:>5}{r['fugidos']:>5}"
                  f"{r['duracao']:>5}{r['custo_total']:>8.1f}{r['drones_usados']:>8}"
                  f"{r['pesquisas']:>6}{r['nos_explorados']:>6}"
                  f"{r['tempo_pesquisa_ms']:>8.2f}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("cenario", nargs="?", default="cenarios/02_dinamico.json")
    p.add_argument("modo", nargs="?", default="direta", choices=ESTRATEGIAS)
    p.add_argument("algoritmo", nargs="?", default="astar", choices=("bfs", "astar"))
    p.add_argument("heuristica", nargs="?", default="referencia", choices=HEURISTICAS)
    p.add_argument("--silencioso", action="store_true", help="sem mapa nem pausas")
    p.add_argument("--comparar", action="store_true", help="corre todas as combinações")
    p.add_argument("--semente", type=int, default=None, help="sorteia onde e quando entram os intrusos (repetível)")# o help serve para documentar o argumento na linha de comando
    args = p.parse_args()

    if args.comparar:
        comparar(args.cenario, args.semente)
        return

    sim = criar(args.cenario, args.modo, args.algoritmo, args.heuristica, args.semente)
    print("Estratégia:", args.modo)
    print("Algoritmo:", args.algoritmo)
    print("Heurística:", args.heuristica if args.algoritmo == "astar" else "Nenhuma")

    sim.executar(mostrar=not args.silencioso)
    if not args.silencioso:
        input("Pressione Enter para ver os registos...")

    print("\n--- Registo ---")
    for tempo, texto in sim.registo:
        print(f"t={tempo:>3}  {texto}")
    mostrar_resultados(sim.resultados())


if __name__ == "__main__":
    main()