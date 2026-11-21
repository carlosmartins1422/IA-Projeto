# PONTO DE ENTRADA
# Uso (a partir da pasta do projeto):
#     python3 src/main.py cenarios/02_dinamico.json
#
# NOTA: nesta fase o main só DEMONSTRA o ciclo da simulação (Fase 3, ponto 1):
#   - cada drone recebe um percurso A* até à posição inicial do primeiro intruso;
#   - cada intruso recebe um percurso A* até à saída mais próxima.
# A escolha de alvos pelos drones (coordenacao.py) será integrada na Fase 4.

import sys

from simulacao import Simulacao
from procura import a_estrela


def main():
    caminho = sys.argv[1] if len(sys.argv) > 1 else "cenarios/02_dinamico.json"
    sim = Simulacao.carregar(caminho)
    detetados = sim.estrategia.atualizar_conhecimento(
        sim.ambiente,
        list(sim.drones.values()),
        list(sim.intrusos.values())
    )
    print("Detetados:", detetados)

    for drone in sim.drones.values():
        plano = sim.estrategia.decidir(sim.ambiente, drone)

        if plano is not None:
            drone.tarefa = plano["alvo"]
            sim.atribuir_percurso(drone.id, plano["caminho"])
                        
            print (f"Drone {drone.id} vai perseguir intruso {plano['alvo']}" 
                   f"até {plano['destino']}, custo={plano['custo']}"
                                         )
        else:
            drone.tarefa = None
            print(f"Drone {drone.id} não tem alvos conhecidos ou alcançáveis.")

            
    locais_bens = { # guarda os locais dos bens disponíveis
        bem["local"]
        for bem in sim.ambiente.bens.values()
        if bem["disponivel"]
    }

    for intruso in sim.intrusos.values():
        resultado = a_estrela(
            sim.ambiente, 
            intruso.posicao, 
            locais_bens, 
            intruso.velocidade
        )

        if resultado["sucesso"]:
            sim.atribuir_percurso(intruso.id, resultado["caminho"])

    sim.executar(mostrar=True, ate_percursos_acabarem=True)

    input("Pressione Enter para ver os registos...")


    print("\n--- Registo ---")
    for tempo, texto in sim.registo:
        print(f"t={tempo:>3}  {texto}")


if __name__ == "__main__":
    main()