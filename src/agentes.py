# AGENTES E COMPORTAMENTOS (por implementar)
# Definir drones (posição, velocidade, autonomia, custo, recarga) e intrusos
# (posição, velocidade, bens recolhidos, estado da missão).
# Criar pelo menos dois perfis distintos: um mais orientado à recolha de bens
# e outro à evasão/fuga; definir como escolhem ações e reagem ao ambiente.

class Drone:
    def __init__(
        self, id, posicao, velocidade,
        energia_atual, energia_max,
        consumo_movimento, consumo_parado,
        taxa_recarga,
        custo_ativacao, custo_voo,
        custo_parado, custo_recarga,
        alcance_deteccao=2
    ):
        self.id = id
        self.posicao = posicao
        self.velocidade = velocidade

        # Bateria
        self.energia_atual = energia_atual
        self.energia_max = energia_max
        self.consumo_movimento = consumo_movimento
        self.consumo_parado = consumo_parado
        self.taxa_recarga = taxa_recarga
        self.estacao_reservada = None

        # Custos operacionais
        self.custo_ativacao = custo_ativacao
        self.custo_voo = custo_voo
        self.custo_parado = custo_parado
        self.custo_recarga = custo_recarga

        # Deteção: nº máximo de saltos (arestas) a que o drone vê um intruso
        self.alcance_deteccao = alcance_deteccao

        # Estado da missão
        self.tarefa = None
        self.alvo = None  # ID do intruso perseguido ou intercetado
        self.estado = "disponivel"

        # Estatísticas
        self.passos_movimento = 0
        self.passos_parado = 0
        self.numero_recargas = 0
        self.foi_ativado = False


PERFIS = {
        "recolhedor": {"max_bens": 2, "evita_drones": False},
        "oportunista": {"max_bens": 1, "evita_drones": True}
    }

class Intruso:
    def __init__(
        self, id, posicao, velocidade, perfil, tempo_entrada=0, alcance_deteccao=2
    ):
        if perfil not in PERFIS:
            raise ValueError(f"Perfil desconhecido: {perfil}")
        
        self.id = id
        self.posicao = posicao
        self.velocidade = velocidade
        self.perfil = perfil
        
        #caracteristicas dos perfis
        self.max_bens = PERFIS[perfil]["max_bens"]
        self.evita_drones = PERFIS[perfil]["evita_drones"]
        
        self.alcance_deteccao = alcance_deteccao
        self.drones_vistos = frozenset()  # posições visíveis na última decisão
        self.drones_conhecidos = {}  # ID -> última posição observada por este intruso
        self.a_fugir = False
        
        
        self.bens_recolhidos = []
        self.estado = "ativo"
        self.tempo_entrada = tempo_entrada

        # Objetivo atual do intruso
        self.objetivo = None
        self.primeira_detecao = None#instante em q foi visto pela primeira vez
        self.tempo_resolucao = None#instante em q foi capturado ou fugiu
        self.capturado_por = None#id do drone q o capturou
