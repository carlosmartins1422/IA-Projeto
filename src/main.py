# PONTO DE ENTRADA
# Uso (a partir da pasta do projeto):
#     python3 src/main.py cenarios/02_dinamico.json
#
# NOTA: nesta fase o main só DEMONSTRA o ciclo da simulação (Fase 3, ponto 1):
#   - cada drone recebe um percurso A* até à posição inicial do primeiro intruso;
#   - cada intruso recebe um percurso A* até à saída mais próxima.
# A escolha de alvos pelos drones (coordenacao.py) será integrada na Fase 4.

import sys
from coordenacao import PerseguicaoDireta, CoordenacaoCooperativa
from simulacao import Simulacao
from procura import a_estrela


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


def main():
    caminho = sys.argv[1] if len(sys.argv) > 1 else "cenarios/02_dinamico.json"
    modo = sys.argv[2] if len(sys.argv) > 2 else "direta"
    algoritmo = sys.argv[3] if len(sys.argv) > 3 else "astar"
    heuristica = sys.argv[4] if len(sys.argv) > 4 else "referencia"

    if algoritmo not in ("bfs", "astar"):
        raise ValueError("Algoritmo desconhecido")

    if heuristica not in ("referencia", "obstaculos", "risco"):
        raise ValueError("Heurística desconhecida")

    if modo == "direta":
        estrategia = PerseguicaoDireta(algoritmo, heuristica)
    elif modo == "cooperativa":
        estrategia = CoordenacaoCooperativa(algoritmo, heuristica)
    else:
        raise ValueError("Estratégia desconhecida")

    sim = Simulacao.carregar(caminho, estrategia=estrategia)

    print("Estratégia:", modo)
    print("Algoritmo:", algoritmo)
    print("Heurística:", heuristica if algoritmo == "astar" else "Nenhuma")

    sim.executar(mostrar=True)

    input("Pressione Enter para ver os registos...")

    print("\n--- Registo ---")
    for tempo, texto in sim.registo:
        print(f"t={tempo:>3}  {texto}")

    mostrar_resultados(sim.resultados())


if __name__ == "__main__":
    main()