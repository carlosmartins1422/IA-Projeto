"""Estado e configuração dos drones e intrusos."""

PERFIS_DRONES = ("sentinela", "guarda", "perimetral", "explorador")


class Drone:
    def __init__(
        self, id, posicao, velocidade,
        energia_atual, energia_max,
        consumo_movimento, consumo_parado,
        taxa_recarga,
        custo_ativacao, custo_voo,
        custo_parado, custo_recarga,
        alcance_deteccao=2,
        perfil="sentinela", bem_atribuido=None, raio_patrulha=2
    ):
        if perfil not in PERFIS_DRONES:
            raise ValueError(f"{id}: perfil de drone desconhecido ({perfil}).")
        if perfil in ("guarda", "perimetral"):
            if not isinstance(bem_atribuido, str) or not bem_atribuido.strip():
                raise ValueError(f"{id}: o perfil {perfil} precisa de um bem_atribuido.")
        elif bem_atribuido is not None:
            raise ValueError(f"{id}: só o guarda ou o perimetral pode ter um bem_atribuido.")
        if type(raio_patrulha) is not int or raio_patrulha < 0:
            raise ValueError(f"{id}: raio_patrulha deve ser um inteiro não negativo.")

        # A posição inicial mantém-se mesmo quando a posição atual muda.
        self.posicao_inicial = posicao
        self.perfil = perfil
        self.bem_atribuido = bem_atribuido
        self.raio_patrulha = raio_patrulha
        self.destino_patrulha = None
        self.circuito = []
        self.configuracao_circuito = None
        self.ultima_visita = {}  # Desempate entre nós observados no mesmo instante.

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
        self.proxima_ativacao_barreira = 0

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
        self.energia_consumida = 0

    def gastar_energia(self, quantidade):
        """Acumula o consumo real, mesmo que a bateria seja recarregada depois."""
        gasto = min(self.energia_atual, quantidade)
        self.energia_atual -= gasto
        self.energia_consumida += gasto


PERFIS = {
        "recolhedor": {"max_bens": 2, "evita_drones": False},
        "cauteloso": {"max_bens": 1, "evita_drones": True},
        "ganancioso": {"max_bens": 3, "evita_drones": False},
        "apressado": {"max_bens": 1, "evita_drones": False},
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
        self.bens_largados = []  # Histórico da captura, separado da carga atual.
        self.estado = "ativo"
        self.tempo_entrada = tempo_entrada

        # Objetivo atual do intruso
        self.objetivo = None
        self.bem_alvo = None  # ID do bem para os perfis com recolha seletiva
        self.primeira_detecao = None#instante em q foi visto pela primeira vez
        self.tempo_resolucao = None#instante em q foi capturado ou fugiu
        self.capturado_por = None#id do drone q o capturou
