import argparse
from procura import PESO_PADRAO, validar_peso
from configuracao import (criar, ESTRATEGIAS, HEURISTICAS, ALGORITMOS, INFORMADOS,
                          combinacoes_procura, nome_procura)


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
    print(f"Bens protegidos: {r['bens_protegidos']}/{r['total_bens']}   "
          f"perdidos: {r['bens_perdidos']}   em posse de intrusos ativos: {r['bens_em_posse']}")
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


def comparar(caminho, semente=None, peso=PESO_PADRAO):
    print(f"{'estratégia':<12}{'procura':<34}{'capt':>5}{'fug':>5}{'t':>5}"
          f"{'custo':>8}{'drones':>8}{'pesq':>6}{'nós':>6}{'ms':>8}")
    for modo in ESTRATEGIAS:
        for algoritmo, heuristica in combinacoes_procura():
            sim = criar(caminho, modo, algoritmo, heuristica, semente, peso)
            sim.executar()
            r = sim.resultados()
            nome = nome_procura(algoritmo, heuristica, peso)
            print(f"{modo:<12}{nome:<34}{r['capturados']:>5}{r['fugidos']:>5}"
                  f"{r['duracao']:>5}{r['custo_total']:>8.1f}{r['drones_usados']:>8}"
                  f"{r['pesquisas']:>6}{r['nos_explorados']:>6}"
                  f"{r['tempo_pesquisa_ms']:>8.2f}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("cenario", nargs="?", default="cenarios_antigos/02_dinamico.json")
    p.add_argument("modo", nargs="?", choices=ESTRATEGIAS)
    p.add_argument("algoritmo", nargs="?", default="astar", choices=ALGORITMOS)
    p.add_argument("heuristica", nargs="?", default="referencia", choices=HEURISTICAS)
    p.add_argument("--gui", action="store_true", help="abre a janela Tkinter")
    p.add_argument("--silencioso", action="store_true", help="sem mapa nem pausas")
    p.add_argument("--comparar", action="store_true", help="corre todas as combinações")
    p.add_argument("--semente", type=int, default=None, help="sorteia onde e quando entram os intrusos (repetível)")# o help serve para documentar o argumento na linha de comando
    p.add_argument("--peso", default=PESO_PADRAO, help="peso do Weighted A* (mínimo 1, padrão 1.5)")
    args = p.parse_args()
    try:
        args.peso = validar_peso(args.peso)
    except ValueError as erro:
        p.error(str(erro))

    if args.gui:
        if args.silencioso or args.comparar:
            p.error("--gui é incompatível com --silencioso e --comparar")
        # O terminal e as experiências continuam a funcionar sem Tkinter.
        try:
            import tkinter as tk
        except ImportError:
            p.error("Tkinter indisponível neste Python. Usa um Python com Tk instalado ou retira --gui.")
        from gui.interface import abrir
        try:
            abrir(args.cenario, args.modo or "cooperativa", args.algoritmo,
                  args.heuristica, args.semente, args.peso)
        except (OSError, ValueError, tk.TclError) as erro:
            p.error(f"Não foi possível abrir a interface gráfica. {erro}")
        return

    if args.comparar:
        comparar(args.cenario, args.semente, args.peso)
        return

    args.modo = args.modo or "direta"
    sim = criar(args.cenario, args.modo, args.algoritmo, args.heuristica, args.semente, args.peso)
    print("Estratégia:", args.modo)
    print("Algoritmo:", ALGORITMOS[args.algoritmo])
    if args.algoritmo == "wastar":
        print("Peso:", args.peso)
    print("Heurística:", args.heuristica if args.algoritmo in INFORMADOS else "Nenhuma")

    sim.executar(mostrar=not args.silencioso)
    if not args.silencioso:
        input("Pressione Enter para ver os registos...")

    print("\n--- Registo ---")
    for tempo, texto in sim.registo:
        print(f"t={tempo:>3}  {texto}")
    mostrar_resultados(sim.resultados())


if __name__ == "__main__":
    main()
