"""Ligação entre a simulação original e a apresentação, sem dependências gráficas."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import json

from ambiente import Ambiente
from configuracao import criar
from procura import custo_aresta, registo_gui, PESO_PADRAO
from coordenacao import saltos_ate
from simulacao import Simulacao

CENARIOS = Path(__file__).resolve().parents[2] / "cenarios"
CENARIOS_ANTIGOS = CENARIOS.parent / "cenarios_antigos"


MAPAS_CRIACAO = {
    "Médio": CENARIOS_ANTIGOS / "02_dinamico.json",
    "Grande": CENARIOS.parent / "assets" / "mapas" / "grande.json",
    "Livre": CENARIOS.parent / "assets" / "mapas" / "livre.json",
}


def quantidade_agentes(valor):
    """Cada grupo da missão precisa de pelo menos um agente."""
    valor = valor.strip()
    if not valor.isdecimal() or int(valor) < 1:
        raise ValueError("Usa um inteiro a partir de 1.")
    return int(valor)


def base_mapa(nome):
    """Importa apenas a estrutura e os obstáculos do mapa escolhido."""
    with MAPAS_CRIACAO[nome].open(encoding="utf-8") as ficheiro:
        origem = json.load(ficheiro)
    return {chave: origem[chave] for chave in ("mapa", "portas", "barreiras")}


def previsualizar_mapa(nome):
    dados = dict(base_mapa(nome), bens=[], saidas=[], recargas=[])
    return Simulacao(Ambiente.de_dados(dados), [], [], perseguicao=False)


def cenario_personalizado(nome, drones, intrusos, elementos):
    """Isola os dados iniciais da missão das edições posteriores do rascunho."""
    dados = base_mapa(nome)
    ultima_entrada = max(i["tempo_entrada"] for i in intrusos)
    dados.update(
        id="personalizado", drones=elementos.validar(drones), intrusos=deepcopy(intrusos),
        bens=deepcopy(list(elementos.bens.values())), saidas=list(elementos.saidas),
        recargas=deepcopy(list(elementos.recargas.values())), eventos=[],
        parametros={"duracao_maxima": ultima_entrada + 100},
    )
    return dados


def caminho_personalizado(nome):
    """Aceita só um nome de ficheiro dentro da pasta de cenários pessoais."""
    nome = nome.strip()
    if nome.lower().endswith(".json"):
        nome = nome[:-5].strip()
    if not re.fullmatch(r"[\w-][\w .-]*", nome) or nome.endswith("."):
        raise ValueError("Usa letras, números, espaços, hífen ou sublinhado, sem indicar pastas.")
    return CENARIOS / "personalizados" / f"{nome}.json"


def guardar_cenario(dados, nome, substituir=False):
    destino = caminho_personalizado(nome)
    conteudo = json.dumps(dict(dados, id=destino.stem), ensure_ascii=False,
                          indent=2, allow_nan=False) + "\n"
    destino.parent.mkdir(parents=True, exist_ok=True)
    # Só publicar o ficheiro depois de a escrita terminar.
    with TemporaryDirectory(dir=destino.parent) as pasta:
        temporario = Path(pasta) / "cenario.tmp"
        temporario.write_text(conteudo, encoding="utf-8")
        if substituir:
            temporario.replace(destino)
        else:
            destino.hardlink_to(temporario)  # Falha se já existir, sem o substituir.
    return destino


def nome_cenario(caminho):
    if caminho.parent == CENARIOS / "personalizados":
        return "Meu · " + caminho.stem
    nome = caminho.stem.replace("_", " ").replace("dinamicoArestasValor1", "arestas unitárias")
    if caminho.parent == CENARIOS_ANTIGOS / "experiencias":
        return "Exp. · " + nome
    if CENARIOS_ANTIGOS in caminho.parents:
        return "Antigo · " + nome
    return nome


def cenarios():
    return sorted(CENARIOS.rglob("*.json")) + sorted(CENARIOS_ANTIGOS.rglob("*.json"))


def grelha(ambiente):
    return not ambiente.coordenadas and all(re.fullmatch(r"[A-Z]\d+", no) for no in ambiente.grafo)


def disposicao(ambiente):
    """Coordenadas lógicas, independentes das dimensões da janela."""
    if grelha(ambiente):
        return {no: (int(no[1:]) - 1, ord(no[0]) - ord("A")) for no in ambiente.grafo}
    if ambiente.coordenadas:
        return ambiente.coordenadas
    return {no: (i % 5, i // 5) for i, no in enumerate(ambiente.grafo)}


def presentes(sim):
    return {**sim.drones, **{k: i for k, i in sim.intrusos.items()
                            if i.tempo_entrada <= sim.tempo and i.estado == "ativo"}}


def nivel_cobertura(tempo, ultima):
    """Classifica a idade da última observação da equipa, em passos."""
    if ultima is None:
        return "Nunca"
    idade = tempo - ultima
    if idade == 0:
        return "Agora"
    if idade <= 3:
        return "1–3"
    if idade <= 6:
        return "4–6"
    return "7+"


def nome_agente(agente):
    return f"{agente.id} - {agente.perfil.capitalize()}"


def info_drone(sim, drone):
    """Atividade e destino de patrulha no instante apresentado pela janela."""
    tarefa = drone.tarefa or ""
    acao = tarefa[:1].upper() + tarefa[1:]
    if drone.estado == "sem_energia":
        return "Sem energia", None
    if drone.alvo or drone.estado != "disponivel":
        return acao or drone.estado.replace("_", " ").capitalize(), None

    percurso = sim.percursos.get(drone.id)
    if drone.perfil == "sentinela":
        posto = drone.posicao_inicial
        if percurso and percurso[-1] == posto:
            return "Regresso ao posto", posto
        return acao or f"Posto {posto}", None

    destino = drone.destino_patrulha
    if destino is not None:
        # A rota perimetral contém a volta inteira. Após cada chegada
        # interessa o próximo nó da ronda, não o último da lista.
        if destino == drone.posicao and drone.id not in sim.movimentos:
            if drone.perfil == "perimetral" and percurso:
                destino = percurso[0]
            else:
                return f"Chegou a {destino}", None
        return acao.partition(" → ")[0] or "Patrulha", destino
    if not acao and drone.bem_atribuido:
        acao = f"Protege {drone.bem_atribuido}"
    return acao or "A aguardar rota", None


def posicoes(sim, pontos):
    """Interpola o progresso dentro de uma aresta sem mover o agente no modelo."""
    pos = {}
    for k, agente in presentes(sim).items():
        x, y = pontos[agente.posicao]
        mov = sim.movimentos.get(k)
        if mov:
            u, v = mov["origem"], mov["destino"]
            total = custo_aresta(sim.ambiente.grafo[u][v], agente.velocidade)
            frac = 1 - mov["tempo_restante"] / total
            x, y = x + (pontos[v][0]-x)*frac, y + (pontos[v][1]-y)*frac
        pos[k] = (x, y)
    return pos


def alcance(sim, ident):
    agente = presentes(sim).get(ident)
    if not agente or ident in sim.movimentos:
        return {}
    if ident in sim.drones and agente.estado != "disponivel":
        return {}
    mapa = sim.ambiente.mapa_voo() if ident in sim.drones else sim.ambiente
    return saltos_ate(mapa, agente.posicao, agente.alcance_deteccao)


def perigo(sim, ident):
    """Mesma vizinhança de risco usada pelo cauteloso na última decisão."""
    intruso = sim.intrusos.get(ident)
    if not intruso or not intruso.evita_drones or intruso.estado != "ativo":
        return set()
    zonas = set(intruso.drones_vistos)
    for no in intruso.drones_vistos:
        zonas.update(sim.ambiente.vizinhos(no))
    zonas.discard(intruso.posicao)
    return zonas


def atualizar_rumos(anterior, atual, rumos):
    """Guarda a última aresta efetivamente percorrida, mesmo que dure um só passo."""
    novos = rumos.copy()
    for ident, agente in presentes(anterior).items():
        origem = agente.posicao
        if ident in atual.capturas_nas_arestas:
            destino = next(no for no in atual.capturas_nas_arestas[ident] if no != origem)
        elif ident in atual.movimentos:
            destino = atual.movimentos[ident]["destino"]
        else:
            destino = atual.agente(ident).posicao
        if origem != destino:
            novos[ident] = (origem, destino)
    return novos


class Missao:
    """Conserva os instantes já calculados para recuar e rever sem novos sorteios."""
    def __init__(self, caminho, estrategia, algoritmo, heuristica, semente=None, peso=PESO_PADRAO):
        sim = criar(caminho, estrategia, algoritmo, heuristica, semente, peso)
        self.historico = []
        self.historico_rumos = []
        self.indice = 0
        self._calcular(sim, inicial=True)

    def _calcular(self, sim, inicial=False):
        procuras = []
        token = registo_gui.set(procuras)
        try:
            if inicial:
                sim.executar(max_passos=0)
            else:
                sim.passo()
        finally:
            registo_gui.reset(token)
        rumos = {} if inicial else atualizar_rumos(self.sim, sim, self.rumos)
        self.historico_rumos.append(rumos)
        self.historico.append((sim, procuras))

    @property
    def rumos(self):
        return self.historico_rumos[self.indice]

    @property
    def sim(self):
        return self.historico[self.indice][0]

    @property
    def procuras(self):
        return self.historico[0 if self.sim.exercicio_procura else self.indice][1]

    def avancar(self):
        if self.sim.terminou():
            return False
        if self.indice + 1 == len(self.historico):
            self._calcular(deepcopy(self.sim))
        self.indice += 1
        return True

    def recuar(self):
        self.indice = max(0, self.indice-1)
