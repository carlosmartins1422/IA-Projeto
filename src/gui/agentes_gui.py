"""Configuração dos agentes no rascunho, antes de existirem bens ou uma missão."""
from math import isfinite
import tkinter as tk
from tkinter import ttk

from agentes import PERFIS, PERFIS_DRONES
from .mapa_gui import Mapa, fonte, BG, CARD, MAPA, MINT, TEXTO, MUTED, VERMELHO

# Campo, legenda e valor inicial. Os custos seguem os do cenário 02.
GERAL = (
    ("velocidade", "Velocidade", 2),
    ("alcance_deteccao", "Alcance", 2),
    ("energia_atual", "Bateria inicial", 100),
    ("energia_max", "Bateria máxima", 100),
    ("raio_patrulha", "Raio de patrulha", 2),
)
AVANCADO = (
    ("consumo_movimento", "Consumo em voo", 2),
    ("consumo_parado", "Consumo parado", 0.5),
    ("taxa_recarga", "Taxa de recarga", 10),
    ("custo_ativacao", "Custo de ativação", 5),
    ("custo_voo", "Custo de voo", 2),
    ("custo_parado", "Custo parado", 0.5),
    ("custo_recarga", "Custo de recarga", 1),
)


CAMPOS_INTRUSO = (
    ("velocidade", "Velocidade", 1),
    ("alcance_deteccao", "Alcance", 2),
    ("tempo_entrada", "Instante de entrada", 0),
)


def novo_intruso(indice):
    dados = {chave: inicial for chave, _, inicial in CAMPOS_INTRUSO}
    return dict(dados, id=f"IN{indice+1}", perfil="recolhedor", posicao="")


def novo_drone(indice):
    dados = {chave: inicial for chave, _, inicial in GERAL + AVANCADO}
    return dict(dados, id=f"DR{indice+1}", perfil="sentinela", posicao="")


def _validar_agente(dados, nos, perfis, campos):
    if dados["posicao"] not in nos:
        raise ValueError("Escolhe a posição inicial no mapa ou na lista.")
    perfil = dados["perfil"]
    if perfil not in perfis:
        raise ValueError("Escolhe um perfil válido.")
    resultado = dict(dados)
    for chave, nome, _ in campos:
        if chave == "raio_patrulha" and perfil not in ("guarda", "perimetral"):
            resultado.pop(chave, None)
            continue
        inteiro = chave in ("alcance_deteccao", "raio_patrulha", "tempo_entrada")
        positivo = chave in ("velocidade", "energia_max", "taxa_recarga")
        try:
            valor = float(str(dados[chave]).strip().replace(",", "."))
        except (ValueError, KeyError):
            raise ValueError(f"{nome} — introduz um número.") from None
        if not isfinite(valor) or valor < 0 or (positivo and valor == 0):
            limite = "maior que zero" if positivo else "igual ou superior a zero"
            raise ValueError(f"{nome} — usa um valor {limite}.")
        if inteiro and not valor.is_integer():
            raise ValueError(f"{nome} — usa um número inteiro.")
        resultado[chave] = int(valor) if valor.is_integer() else valor
    return resultado


def validar_intruso(dados, nos):
    return _validar_agente(dados, nos, PERFIS, CAMPOS_INTRUSO)


def validar_drone(dados, nos):
    resultado = _validar_agente(dados, nos, PERFIS_DRONES, GERAL + AVANCADO)
    if resultado["energia_atual"] > resultado["energia_max"]:
        raise ValueError("A bateria inicial ultrapassa a capacidade máxima.")
    return resultado


class MapaCriacao(Mapa):
    """Mantém a posição selecionada visível mesmo após mudar o zoom."""
    selecionar_no = None
    marcadores = ()
    editar_elementos = False

    def clique(self, e):
        super().clique(e)
        if self.arrastou or not self.selecionar_no:
            return
        for no, (x, y) in self.pontos.items():
            if abs(x-self.canvasx(e.x)) <= self.raio and abs(y-self.canvasy(e.y)) <= self.raio:
                self.selecionar_no(no)
                return

    def desenhar(self, *args, **kwargs):
        super().desenhar(*args, **kwargs)
        self.marcar(self.marcadores)

    def marcar(self, agentes):
        self.marcadores = agentes
        self.delete("rascunho")
        ocupados = set()
        if self.editar_elementos:
            a = self.sim.ambiente
            ocupados = a.saidas | {b["local"] for b in a.bens.values()} | {r["local"] for r in a.estacoes.values()}
        for d in agentes:
            if d["posicao"] not in self.pontos:
                continue
            x, y = self.pontos[d["posicao"]]
            if d["posicao"] in ocupados:
                # Deixar o centro livre para o bem, a saída ou a recarga.
                x += self.raio * .75
                y -= self.raio * .75
            elif not self.editar_elementos and d is agentes[-1]:
                r = self.raio + 3
                self.create_oval(x-r,y-r,x+r,y+r,outline=MINT,width=2,tags="rascunho")
            tamanho = self.tamanho * .6 if d["posicao"] in ocupados else self.tamanho
            self.create_image(x,y,image=self.graficos.obter(d["perfil"],tamanho),tags="rascunho")


class FormularioAgente(tk.Frame):
    def __init__(self, pai, vista):
        super().__init__(pai, bg=CARD)
        self.vista = vista
        self.valores = {}
        self.erro = tk.Label(self,bg=CARD,fg=VERMELHO,font=fonte(12),wraplength=232,justify="left")
        self.erro.pack(side="bottom",pady=6)
        geral = self.criar_campos()
        self.aviso = tk.Label(geral,bg=CARD,fg=MUTED,font=fonte(12),wraplength=220,justify="left")
        self.aviso.pack(anchor="w",padx=8,pady=8)
        self.valores["perfil"].trace_add("write",self.atualizar)
        self.valores["posicao"].trace_add("write",self.atualizar)

    def linha(self, pai, chave, nome, opcoes=None):
        linha = tk.Frame(pai,bg=CARD)
        linha.pack(fill="x",padx=7,pady=6)
        tk.Label(linha,text=nome,font=fonte(12),fg=TEXTO,bg=CARD).pack(side="left")
        var = self.valores[chave] = tk.StringVar(self)
        var.trace_add("write",lambda *_: self.erro.configure(text=""))
        if opcoes is not None:
            campo = ttk.Combobox(linha,textvariable=var,values=opcoes,state="readonly",
                                 width=12,font=fonte(12))
        else:
            campo = tk.Entry(linha,textvariable=var,bg=MAPA,fg=TEXTO,insertbackground=TEXTO,
                             font=fonte(13),width=8,justify="center",relief="flat",
                             highlightbackground="#394f69",highlightcolor=MINT,highlightthickness=1)
        campo.pack(side="right",ipady=4)
        return campo

    def abrir(self, dados, anteriores):
        self.anteriores = anteriores
        self.ident = dados["id"]
        self.posicao.configure(values=list(self.vista.pontos))
        self.vista.selecionar_no = self.valores["posicao"].set
        for chave, var in self.valores.items():
            valor = dados.get(chave, 2)  # O raio é omitido nos perfis sem bem.
            var.set(valor.capitalize() if chave == "perfil" else valor)
        self.atualizar()

    def ler(self):
        dados = {k:v.get() for k,v in self.valores.items()}
        dados["perfil"] = dados["perfil"].lower()
        dados["id"] = self.ident
        return dados

    def atualizar(self, *_):
        dados = self.ler()
        if not dados["perfil"]:
            return
        self.explicar(dados["perfil"])
        self.vista.marcar([*self.anteriores, dados])


class FormularioIntruso(FormularioAgente):
    def criar_campos(self):
        geral = tk.Frame(self,bg=CARD)
        geral.pack(fill="both",expand=True,padx=10,pady=(12,0))
        self.linha(geral,"perfil","Perfil",[p.capitalize() for p in PERFIS])
        self.posicao = self.linha(geral,"posicao","Posição",[])
        for chave, nome, _ in CAMPOS_INTRUSO:
            self.linha(geral,chave,nome)
        return geral

    def explicar(self, perfil):
        regras = PERFIS[perfil]
        limite = regras["max_bens"]
        bens = "1 bem" if limite == 1 else f"{limite} bens"
        evasao = "Evita os drones." if regras["evita_drones"] else "Não evita os drones."
        criterio = {
            "ambicioso": "Prefere o bem de maior valor.",
            "apressado": "Minimiza o tempo até ao bem e depois à saída.",
            "recolhedor": "Prefere o melhor valor por passo.",
            "oportunista": "Procura um bem próximo por um caminho seguro.",
        }[perfil]
        self.aviso.configure(text=f"{criterio} Recolhe até {bens}. {evasao}\n\n"
                             "Clica no mapa para escolher a posição de entrada. "
                             "Usa o instante 0 para entrar logo no início.")


class FormularioDrone(FormularioAgente):
    def criar_campos(self):
        estilo = ttk.Style(self)
        estilo.configure("Drone.TNotebook",background=CARD,borderwidth=0)
        estilo.configure("Drone.TNotebook.Tab",font=fonte(12,True),padding=(12,7),
                         background=MAPA,foreground=TEXTO,borderwidth=0)
        estilo.map("Drone.TNotebook.Tab",background=[("selected",MINT)],
                   foreground=[("selected",BG)])
        self.abas = ttk.Notebook(self,style="Drone.TNotebook")
        self.abas.pack(fill="both",expand=True,padx=10,pady=(12,0))
        geral, avancado = (tk.Frame(self.abas,bg=CARD) for _ in range(2))
        self.abas.add(geral,text=" Geral ")
        self.abas.add(avancado,text=" Avançado ")
        self.linha(geral,"perfil","Perfil",[p.capitalize() for p in PERFIS_DRONES])
        self.posicao = self.linha(geral,"posicao","Posição",[])
        for aba, campos in ((geral, GERAL), (avancado, AVANCADO)):
            for chave, nome, _ in campos:
                campo = self.linha(aba,chave,nome)
                if chave == "raio_patrulha":
                    self.raio = campo.master
        return geral

    def abrir(self, dados, anteriores):
        self.abas.select(0)
        super().abrir(dados, anteriores)

    def explicar(self, perfil):
        if perfil in ("guarda","perimetral"):
            self.raio.pack(before=self.aviso,fill="x",padx=7,pady=6)
            self.aviso.configure(text="O bem a proteger será escolhido depois de configurares os intrusos.")
        else:
            self.raio.pack_forget()
            self.aviso.configure(text="Clica num nó do mapa para escolher a posição inicial.")
