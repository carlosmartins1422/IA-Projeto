"""OmniGuard · simulador gráfico. Executar com python3 src/main.py --gui."""
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from copy import deepcopy
from time import monotonic

from procura import PESO_PADRAO, validar_peso
from configuracao import HEURISTICAS, ALGORITMOS, INFORMADOS

from .mapa_gui import (Mapa, fonte, BG, CARD, MAPA, BORDA, TEXTO, MUTED,
                      MINT, AZUL, VERMELHO, LARANJA, OURO, CIANO, VERDE, LILAS, cor_agente, CORES_COBERTURA)
from .graficos import Graficos, imagem_agente
from .elementos_gui import Elementos, PainelElementos, ResumoCenario
from .agentes_gui import (FormularioDrone, FormularioIntruso, MapaCriacao,
                          novo_drone, novo_intruso, validar_drone, validar_intruso)
from .missao_gui import Missao, CENARIOS, cenarios, presentes, info_drone, nome_agente
from .missao_gui import guardar_cenario, nome_cenario, caminho_personalizado
from .missao_gui import MAPAS_CRIACAO, previsualizar_mapa, quantidade_agentes, cenario_personalizado

BOTAO = "#20334b"
SELECAO = "#1b3947"
CORES_RESULTADO = {
    "falhanço": VERMELHO,
    "falhanço parcial": LARANJA,
    "sucesso parcial": OURO,
    "sucesso total": VERDE,
}


def texto(pai, valor, tamanho=13, cor=TEXTO, forte=False, mono=False, **kw):
    return tk.Label(pai, text=valor, bg=pai["bg"], fg=cor, font=fonte(tamanho,forte,mono),
                    bd=0, padx=0, pady=0, **kw)


def botao(pai, nome, acao, principal=False, largura=0):
    fundo = MINT if principal else BOTAO
    cor = BG if principal else TEXTO
    b = tk.Button(pai, text=nome, command=acao, font=fonte(13,True), bg=fundo, fg=cor,
                  activebackground="#80f1d2" if principal else "#365270", activeforeground=cor,
                  highlightthickness=0, relief="flat", bd=0, cursor="hand2", width=largura,
                  padx=11, pady=8, disabledforeground="#62758a")
    return b


class Interface:
    def __init__(self, raiz, caminho, modo, algoritmo, heuristica, semente, peso=PESO_PADRAO):
        self.raiz = raiz
        raiz.title("OmniGuard  ·  Simulação de interceção")
        raiz.configure(bg=BG)
        sw, sh = raiz.winfo_screenwidth(), raiz.winfo_screenheight()
        raiz.geometry(f"{min(1360,sw-32)}x{min(890,sh-85)}")
        raiz.minsize(940,650)
        self.missao = self.foco = self.anterior = None
        self.ativo = False
        self.pendente = False
        self.timer = self.animacao = self.resize = None
        self.escolha = None
        self.mapa_escolhido = None
        self.drones_rascunho = []
        self.intrusos_rascunho = []
        self.elementos_rascunho = Elementos()
        self.quantidades = {"Drones": 1, "Intrusos": 1}
        self.aba = "Eventos"
        self.opcoes = {}
        self.dados = {}
        self.velocidade = tk.StringVar(value="1×")
        self.graficos = Graficos(raiz)
        self.estilo()
        self.cabecalho()
        self.configuracao(caminho, modo, algoritmo, heuristica, semente, peso)
        self.controlos()
        corpo = tk.Frame(raiz,bg=BG)
        corpo.pack(fill="both",expand=True,padx=16,pady=(0,10))
        self.painel = tk.Frame(corpo,bg=CARD,width=347)
        self.painel.pack(side="right",fill="y",padx=(12,0))
        self.painel.pack_propagate(False)
        self.lateral()
        self.area_mapa(corpo)
        raiz.bind("<space>",lambda e:self.tecla(e,self.alternar))
        raiz.bind("<Return>",lambda e:self.tecla(e,self.passo))
        raiz.bind("<Right>",lambda e:self.tecla(e,self.passo))
        raiz.bind("<Left>",lambda e:self.tecla(e,self.recuar))
        raiz.bind("<Escape>",lambda e:self.pausar())
        raiz.bind("<F11>", lambda e: raiz.attributes("-fullscreen", not raiz.attributes("-fullscreen")))
        raiz.bind("<plus>", lambda e: self.tecla(e, lambda: self.mapa.ampliar(1.25)))
        raiz.bind("<minus>", lambda e: self.tecla(e, lambda: self.mapa.ampliar(0.8)))
        raiz.bind("<Home>", lambda e: self.tecla(e, self.mapa.repor))
        raiz.protocol("WM_DELETE_WINDOW", raiz.destroy)
        self.nova((caminho, modo, algoritmo, heuristica, self.semente.get(), peso))
        self.raiz.focus_set()

    def tecla(self,e,acao):
        if not isinstance(e.widget,(tk.Entry,ttk.Combobox,tk.Button,tk.Checkbutton)):
            acao()
            return "break"

    def estilo(self):
        st = ttk.Style(self.raiz)
        st.theme_use("clam")
        st.configure("TCombobox", fieldbackground=BOTAO, background=BOTAO, foreground=TEXTO,
                     arrowcolor=MINT, padding=6, bordercolor=BOTAO, lightcolor=BOTAO, darkcolor=BOTAO)
        st.map("TCombobox",fieldbackground=[("disabled",MAPA),("readonly",BOTAO)],
               foreground=[("disabled",MUTED),("readonly",TEXTO)],
               selectbackground=[("readonly",BOTAO)],selectforeground=[("readonly",TEXTO)])
        for estilo in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
            st.configure(estilo, troughcolor=MAPA, background=BORDA, bordercolor=MAPA,
                         lightcolor=BORDA, darkcolor=BORDA, arrowcolor=MUTED, arrowsize=11)
            st.map(estilo, background=[("active", MUTED)])
        for k,v in [("background",BOTAO),("foreground",TEXTO),("selectBackground",MINT),
                    ("selectForeground",BG),("font",fonte(13))]:
            self.raiz.option_add("*TCombobox*Listbox."+k,v)

    def cabecalho(self):
        topo = tk.Frame(self.raiz,bg=BG)
        topo.pack(fill="x",padx=18,pady=(12,10))
        self.logo = tk.Label(topo, bg=BG, image=self.graficos.obter("drone", 38))
        self.logo.pack(side="left")
        texto(topo,"OmniGuard",22,TEXTO,True).pack(side="left",padx=(9,20))
        self.estado = texto(topo,"",11,MINT,True,True)
        self.estado.pack(side="left")
        botao(topo,"Resultados  ↗",self.resultados).pack(side="right")
        self.metricas = texto(topo,"",12,MUTED,True)
        self.metricas.pack(side="right",padx=16)

    def configuracao(self, caminho, modo, algoritmo, heuristica, semente, peso=PESO_PADRAO):
        barra = tk.Frame(self.raiz,bg=CARD)
        barra.pack(fill="x",padx=16,pady=(0,11))
        self.ficheiros = {}
        for p in cenarios():
            nome = nome_cenario(p)
            if nome in self.ficheiros:
                nome = str(p.relative_to(CENARIOS.parent))
            self.ficheiros[nome] = p
        if caminho not in self.ficheiros.values():
            self.ficheiros[str(caminho)] = caminho
        indice_cenario = list(self.ficheiros.values()).index(caminho)
        self.modos = {"Cooperativa": "cooperativa", "Direta": "direta",
                      "Coop. + barreiras": "barreiras", "Coop. económica": "economica"}
        self.algoritmos = {nome: chave for chave, nome in ALGORITMOS.items()}
        configs = [
            ("cenario","Cenário",list(self.ficheiros),indice_cenario,3),
            ("modo","Estratégia",list(self.modos),list(self.modos.values()).index(modo),2),
            ("alg","Algoritmo",list(self.algoritmos),list(ALGORITMOS).index(algoritmo),2),
            ("heur","Heurística",["Referência","Obstáculos","Risco"],HEURISTICAS.index(heuristica),2),
            ("seed","Semente",None,0,1)]
        self.peso = tk.StringVar(value=f"{peso:g}")
        self.titulo_peso = texto(barra,"Peso",11,MUTED,True)
        self.titulo_peso.grid(row=0,column=4,sticky="w",padx=(10,0),pady=(8,4))
        self.campo_peso = tk.Entry(barra,textvariable=self.peso,bg=BOTAO,fg=TEXTO,
                                   insertbackground=MINT,font=fonte(13),width=5,justify="center",relief="flat")
        self.campo_peso.grid(row=1,column=4,sticky="nsew",padx=(10,0),pady=(0,11))
        self.campo_peso.bind("<Return>",self.carregar)
        self.peso.trace_add("write",lambda *_: self.configurou())
        for col,(chave,titulo,valores,indice,largura) in enumerate(configs):
            if chave == "seed":
                col = 5
            barra.columnconfigure(col,weight=largura)
            texto(barra,titulo,11,MUTED,True).grid(row=0,column=col,sticky="w",padx=(12,0),pady=(8,4))
            if valores:
                w = ttk.Combobox(barra,values=valores,state="readonly",font=fonte(13),width=6*largura)
                w.current(indice)
                w.bind("<<ComboboxSelected>>",self.configurou)
            else:
                self.semente = tk.StringVar(value="" if semente is None else str(semente))
                w = tk.Entry(barra,textvariable=self.semente,bg=BOTAO,fg=TEXTO,insertbackground=MINT,relief="flat",
                             font=fonte(13,False,True),width=7,justify="center")
                w.bind("<Return>",self.carregar)
                self.semente.trace_add("write", lambda *_: self.configurou())
            w.grid(row=1,column=col,sticky="nsew",padx=(12,0),pady=(0,11))
            self.dados[chave] = w
        self.atualizar_campos_procura()
        self.aplicar = botao(barra,"Aplicar",self.carregar,largura=9)
        self.aplicar.grid(row=1,column=6,padx=12,pady=(0,11),sticky="ns")

        self.rascunho = texto(barra,"",11,MINT,True)
        self.rascunho.grid(row=0,column=7,sticky="w",pady=(8,4))
        botao(barra,"Criar cenário",self.criar_cenario,True).grid(
            row=1,column=7,padx=(0,12),pady=(0,11),sticky="ns")

    def criar_cenario(self):
        self.pausar()
        janela = tk.Toplevel(self.raiz,bg=BG)
        janela.title("Criar cenário")
        janela.transient(self.raiz)
        janela.resizable(False,False)
        x = self.raiz.winfo_rootx() + (self.raiz.winfo_width()-900)//2
        y = self.raiz.winfo_rooty() + (self.raiz.winfo_height()-604)//2
        janela.geometry(f"900x604+{max(0,x)}+{max(0,y)}")
        topo = tk.Frame(janela,bg=BG)
        topo.pack(fill="x",padx=20,pady=(10,6))
        topo.configure(height=34)
        topo.pack_propagate(False)
        titulo = texto(topo,"1 · Escolhe o mapa",21,TEXTO,True)
        titulo.pack(side="left")
        exportar = tk.Frame(topo,bg=BG)
        texto(exportar,"Nome",12,MUTED).pack(side="left",padx=8)
        nome_json = tk.Entry(exportar,bg=CARD,fg=TEXTO,insertbackground=TEXTO,
                             font=fonte(13),width=22,relief="flat")
        nome_json.pack(side="left",ipady=8,padx=(0,8))
        rodape = tk.Frame(janela,bg=BG)
        rodape.pack(side="bottom",fill="x",padx=20,pady=12)
        lateral = tk.Frame(janela,bg=CARD,width=182)
        lateral.pack(side="left",fill="y",padx=(20,12))
        lateral.pack_propagate(False)
        lista = tk.Frame(lateral,bg=CARD)
        lista.pack(fill="both",expand=True)
        escolha = tk.StringVar(janela,value=self.mapa_escolhido or "Médio")
        detalhe = texto(rodape,"",12,MUTED,wraplength=345,justify="left")
        detalhe.pack(side="left")
        resumo = texto(lista,"",12,MUTED,justify="left")
        vista = MapaCriacao(janela,lambda _: None,lambda msg: detalhe.configure(
            text=msg or "Passa o rato sobre o mapa para ver detalhes."),self.graficos)
        vista.pack(fill="both",expand=True,padx=(0,20))
        opcoes = dict(rotas=False,alcance=False,perigo=False,custos=False,cobertura=False)

        def redimensionar_vista(event):
            if hasattr(vista, "sim"):
                vista.desenhar(vista.sim,None,opcoes)

        vista.bind("<Configure>",redimensionar_vista)
        botoes = {}
        def mostrar():
            for nome, botao_mapa in botoes.items():
                botao_mapa.configure(fg=MINT if nome == escolha.get() else TEXTO)
            sim = previsualizar_mapa(escolha.get())
            a = sim.ambiente
            resumo.configure(text=f"Nós  {len(a.grafo)}\nPortas  {len(a.portas)}\n"
                             f"Barreiras  {len(a.barreiras)}")
            detalhe.configure(text="Passa o rato sobre o mapa para ver detalhes.")
            vista.zoom = 1
            vista.xview_moveto(0)
            vista.yview_moveto(0)
            vista.desenhar(sim,None,opcoes)

        agentes = tk.Frame(lateral,bg=CARD)
        campos = {}
        erro = texto(agentes,"",12,VERMELHO,wraplength=152,justify="left")

        def ajustar(campo, delta):
            try:
                valor = quantidade_agentes(campo.get())
            except ValueError:
                valor = 0
            campo.set(str(max(1,valor+delta)))

        for grupo, inicial in self.quantidades.items():
            texto(agentes,grupo,14,TEXTO,True).pack(anchor="w",padx=15,pady=(22,8))
            linha = tk.Frame(agentes,bg=CARD)
            linha.pack(fill="x",padx=15)
            valor = tk.StringVar(janela,value=str(inicial))
            valor.trace_add("write",lambda *_: erro.configure(text=""))
            campo = tk.Entry(linha,textvariable=valor,width=4,justify="center",font=fonte(17,True),
                             bg=MAPA,fg=TEXTO,insertbackground=TEXTO,relief="flat")
            campos[grupo] = (campo,valor)
            botao(linha,"−",lambda c=valor: ajustar(c,-1)).pack(side="left")
            botao(linha,"+",lambda c=valor: ajustar(c,1)).pack(side="right")
            campo.pack(fill="both",expand=True,padx=5)
        erro.pack(anchor="w",padx=15,pady=14)

        elementos = PainelElementos(lateral, vista)
        revisao = ResumoCenario(lateral)
        por_mapa = {self.mapa_escolhido: deepcopy(self.elementos_rascunho)}
        form_drone = FormularioDrone(lateral, vista)
        form_intruso = FormularioIntruso(lateral, vista)
        formulario = form_drone
        intrusos = [i.copy() for i in self.intrusos_rascunho]
        drones = [d.copy() for d in self.drones_rascunho]
        indice = 0
        valores = {}

        def quantidades():
            lista.pack_forget()
            formulario.pack_forget()
            vista.selecionar_no = None
            vista.marcar([])
            lateral.configure(width=182)
            agentes.pack(fill="both",expand=True)
            titulo.configure(text=f"2 · Quantidade de agentes  ·  {escolha.get()}")
            anterior.pack(side="right")
            seguinte.configure(text="Configurar drones")
            campos["Drones"][0].focus_set()
            campos["Drones"][0].selection_range(0,"end")

        def editar_agente(numero):
            nonlocal indice, formulario
            indice = numero
            agentes.pack_forget()
            formulario.pack_forget()
            if indice < valores["Drones"]:
                formulario = form_drone
                grupo, local, total = drones, indice, valores["Drones"]
                if local == len(drones):
                    drones.append(novo_drone(local))
                anteriores = drones[:local]
                passo = 3
                acao = "Próximo drone" if local+1 < total else "Configurar intrusos"
            else:
                formulario = form_intruso
                grupo, local, total = intrusos, indice-valores["Drones"], valores["Intrusos"]
                if local == len(intrusos):
                    intrusos.append(novo_intruso(local))
                anteriores = drones[:valores["Drones"]] + intrusos[:local]
                passo = 4
                acao = "Próximo intruso" if local+1 < total else "Configurar mapa"
            dados = grupo[local]
            if dados["posicao"] not in vista.pontos:
                dados["posicao"] = ""
            lateral.configure(width=260)
            formulario.pack(fill="both",expand=True)
            titulo.configure(text=f"{passo} · Configurar {dados['id']}  ·  {local+1} de {total}  ·  {escolha.get()}")
            seguinte.configure(text=acao)
            formulario.abrir(dados,anteriores)
            janela.focus_set()

        def guardar_agente(validar):
            dados = formulario.ler()
            if formulario is form_drone:
                drones[indice] = validar_drone(dados,vista.pontos) if validar else dados
            else:
                local = indice - valores["Drones"]
                intrusos[local] = validar_intruso(dados,vista.pontos) if validar else dados

        def editar_elementos():
            formulario.pack_forget()
            elementos.pack(fill="both",expand=True)
            titulo.configure(text=f"5 · Bens, saídas e recargas  ·  {escolha.get()}")
            seguinte.configure(text="Rever cenário")
            elementos.abrir(por_mapa.setdefault(escolha.get(), Elementos()),
                            drones[:valores["Drones"]], intrusos[:valores["Intrusos"]])
            janela.focus_set()

        def voltar():
            if revisao.winfo_manager():
                revisao.pack_forget()
                exportar.pack_forget()
                guardar.pack_forget()
                editar_elementos()
                return
            if elementos.winfo_manager():
                elementos.pack_forget()
                vista.editar_elementos = False
                vista.marcar([])
                vista.desenhar(previsualizar_mapa(escolha.get()),None,opcoes)
                editar_agente(indice)
                return
            if formulario.winfo_manager():
                guardar_agente(validar=False)
                if indice:
                    editar_agente(indice-1)
                else:
                    quantidades()
                return
            agentes.pack_forget()
            lista.pack(fill="both",expand=True)
            titulo.configure(text="1 · Escolhe o mapa")
            anterior.pack_forget()
            seguinte.configure(text="Escolher mapa")
            janela.focus_set()

        def avancar():
            if lista.winfo_manager():
                quantidades()
                return
            if agentes.winfo_manager():
                for grupo, (campo, valor) in campos.items():
                    try:
                        valores[grupo] = quantidade_agentes(valor.get())
                    except ValueError:
                        erro.configure(text=f"Indica um número inteiro de {grupo.lower()} a partir de 1.")
                        campo.focus_set()
                        campo.selection_range(0,"end")
                        return
                editar_agente(0)
                return
            if revisao.winfo_manager():
                iniciar()
                return
            if elementos.winfo_manager():
                rever()
                return
            try:
                guardar_agente(validar=True)
            except ValueError as exc:
                formulario.erro.configure(text=str(exc))
                return
            if indice+1 < valores["Drones"] + valores["Intrusos"]:
                editar_agente(indice+1)
            else:
                editar_elementos()

        def rever():
            try:
                dados = cenario_personalizado(escolha.get(), drones[:valores["Drones"]],
                                               intrusos[:valores["Intrusos"]], elementos.dados)
            except ValueError as exc:
                elementos.erro.configure(text=str(exc))
                return
            elementos.pack_forget()
            vista.selecionar_no = None
            revisao.pack(fill="both",expand=True)
            exportar.pack(side="right")
            titulo.configure(text=f"6 · Confirmar cenário  ·  {escolha.get()}")
            procura = [self.dados[k].get() for k in ("modo","alg")]
            if self.algoritmos[procura[1]] in INFORMADOS:
                procura.append(self.dados["heur"].get())
            if self.algoritmos[procura[1]] == "wastar":
                procura.append(f"Peso {self.peso.get()}")
            revisao.mostrar(dados," · ".join(procura))
            seguinte.configure(text="Iniciar simulação")
            guardar.pack(side="right",padx=(0,10))
            janela.focus_set()

        def gravar_json():
            nome = nome_json.get()
            try:
                destino = caminho_personalizado(nome)
                substituir = destino.exists()
                if substituir and not messagebox.askyesno(
                        "Substituir cenário?", f"Já existe {destino.name}. Queres substituí-lo?",
                        parent=janela, default="no"):
                    return
                caminho = guardar_cenario(revisao.dados, nome, substituir)
            except (ValueError, OSError) as exc:
                messagebox.showerror("Não foi possível guardar",str(exc),parent=janela)
                nome_json.focus_set()
                return
            etiqueta = nome_cenario(caminho)
            self.ficheiros[etiqueta] = caminho
            self.dados["cenario"].configure(values=list(self.ficheiros))
            messagebox.showinfo("Cenário guardado",
                                f"{caminho.relative_to(CENARIOS.parent)}\n\n"
                                f"Disponível na lista como «{etiqueta}».",parent=janela)
            janela.focus_set()

        botao(exportar,"Guardar JSON",gravar_json).pack(side="right")

        def iniciar():
            try:
                self.iniciar_personalizado(revisao.dados)
            except (ValueError, KeyError, OSError) as exc:
                messagebox.showerror("Cenário inválido",str(exc),parent=janela)
                return
            guardar_rascunho()
            self.raiz.focus_set()

        def guardar_rascunho():
            configurados = deepcopy(revisao.dados["drones"])
            self.mapa_escolhido = escolha.get()
            self.quantidades = valores
            self.drones_rascunho = configurados
            self.elementos_rascunho = elementos.dados
            self.elementos_rascunho.atribuicoes = {
                d["id"]: d["bem_atribuido"] for d in configurados if "bem_atribuido" in d
            }
            self.intrusos_rascunho = intrusos[:valores["Intrusos"]]
            self.rascunho.configure(text=f"{escolha.get()} · {valores['Drones']} D · {valores['Intrusos']} I")
            janela.destroy()

        tipos = {"Médio":"Grelha 6 × 6","Grande":"Grelha 10 × 10","Livre":"Grafo · 40 nós"}
        for nome in MAPAS_CRIACAO:
            botoes[nome] = tk.Radiobutton(lista,text=f"{nome}\n{tipos[nome]}",variable=escolha,value=nome,
                           command=mostrar,indicatoron=False,anchor="w",justify="left",
                           width=15,padx=12,pady=12,font=fonte(13,True),cursor="hand2",
                           bg=BOTAO,fg=TEXTO,selectcolor=SELECAO,activebackground=SELECAO,
                           activeforeground=MINT,relief="flat",offrelief="flat",bd=0,
                           highlightthickness=0)
            botoes[nome].pack(padx=10,pady=(10,0))
        texto(lista,"Neste mapa",13,MINT,True).pack(anchor="w",padx=18,pady=(24,8))
        resumo.pack(anchor="w",padx=18)
        texto(lista,"Depois de configurar os intrusos, escolhes onde colocar os bens, "
              "as saídas e as recargas.",12,MUTED,justify="left",wraplength=140).pack(
                  anchor="w",padx=18,pady=20)
        seguinte = botao(rodape,"Escolher mapa",avancar,True)
        seguinte.pack(side="right")
        anterior = botao(rodape,"Voltar",voltar)
        guardar = botao(rodape,"Guardar rascunho",guardar_rascunho)
        botao(rodape,"Cancelar",janela.destroy).pack(side="right",padx=10)
        janela.bind("<Escape>",lambda e: janela.destroy())
        janela.bind("<Return>",lambda e: gravar_json() if e.widget == nome_json else avancar())
        janela.grab_set()
        janela.focus_set()
        janela.update_idletasks()
        mostrar()

    def atualizar_campos_procura(self):
        algoritmo = self.algoritmos[self.dados["alg"].get()]
        self.dados["heur"].configure(state="readonly" if algoritmo in INFORMADOS else "disabled")
        for campo in (self.titulo_peso, self.campo_peso):
            if algoritmo == "wastar":
                campo.grid()
            else:
                campo.grid_remove()

    def configurou(self,event=None):
        self.pendente = True
        self.pausar()
        self.atualizar_campos_procura()
        self.aplicar.configure(bg=MINT,fg=BG)
        self.estado.configure(text="●  APLICAR ALTERAÇÕES",fg=OURO)

    def controlos(self):
        barra = tk.Frame(self.raiz,bg=CARD)
        barra.pack(side="bottom",fill="x",padx=16,pady=(0,14))
        self.play = botao(barra,"▶  Iniciar",self.alternar,True,10)
        self.voltar = botao(barra,"‹  Voltar",self.recuar)
        self.seguinte = botao(barra,"Passo  ›",self.passo)
        for b in (self.play,self.voltar,self.seguinte,botao(barra,"↻  Reiniciar",self.reiniciar)):
            b.pack(side="left",padx=(9,0),pady=10)
        self.tempo = texto(barra,"",15,MINT,True,True)
        self.tempo.pack(side="right",padx=17)
        self.progresso = tk.Canvas(barra,bg=BOTAO,height=5,width=40,highlightthickness=0)
        self.progresso.pack(side="right",fill="x",expand=True,padx=(18,0))
        self.progresso.bind("<Configure>",lambda e:self.atualizar_barra())
        texto(barra,"Ritmo",12,MUTED).pack(side="left",padx=(18,8))
        for v in ("0,5×","1×","2×","4×"):
            tk.Radiobutton(barra,text=v,value=v,variable=self.velocidade,fg=TEXTO,bg=BOTAO,
                           activebackground=SELECAO,activeforeground=TEXTO,selectcolor="#156255",
                           relief="flat",offrelief="flat",indicatoron=False,bd=0,highlightthickness=0,
                           cursor="hand2",font=fonte(12,True),pady=7,padx=8).pack(side="left",padx=1)

    def area_mapa(self,pai):
        corpo = tk.Frame(pai,bg=MAPA)
        corpo.pack(fill="both",expand=True)
        barra = tk.Frame(corpo,bg=MAPA)
        barra.pack(fill="x",padx=12,pady=10)
        texto(barra, "Mapa", 16, TEXTO, True).pack(side="left", padx=(3, 8))
        for nome,chave in [("Rotas","rotas"),("Alcance","alcance"),("Perigo","perigo"),("Custos","custos"),("Cobertura","cobertura")]:
            var = tk.BooleanVar(value=chave in ("custos","rotas"))
            self.opcoes[chave]=var
            tk.Checkbutton(barra,text=nome,variable=var,bg=MAPA,fg=TEXTO,selectcolor=BOTAO,
                           activebackground=MAPA,activeforeground=MINT,font=fonte(12),cursor="hand2",
                           highlightthickness=0,command=self.desenhar).pack(side="left",padx=3)
        self.todos = botao(barra,"Todos",lambda:self.selecionar(None))
        self.todos.pack(side="right")
        rodape = tk.Frame(corpo,bg=MAPA)
        rodape.pack(side="bottom",fill="x",padx=14,pady=(0,10))
        self.legenda_cobertura = tk.Frame(rodape,bg=MAPA)
        self.total_cobertura = texto(self.legenda_cobertura,"",11,TEXTO,True)
        self.total_cobertura.pack(side="left",padx=(0,12))
        for nivel, cor in CORES_COBERTURA.items():
            texto(self.legenda_cobertura,"■ "+(nivel+" passos" if nivel=="7+" else nivel),11,cor,True).pack(side="left",padx=(0,10))
        self.info = texto(rodape,"",12,MUTED)
        self.info.pack(anchor="w",pady=(3,9))
        legenda = tk.Frame(rodape,bg=MAPA)
        legenda.pack(fill="x")
        for nome, tipo in [("Bem", "bem"), ("Recarga", "recarga"), ("Inativa", "avaria"),
                           ("Saída", "saida"), ("Porta", "porta_fechada"), ("Barreira", "barreira_ativa")]:
            item = tk.Label(legenda, bg=MAPA, fg=TEXTO, font=fonte(11), compound="left",
                            text=" " + nome, image=self.graficos.obter(tipo, 22))
            item.pack(side="left", padx=(0, 8))
        self.mapa = Mapa(corpo,self.selecionar,self.informar,self.graficos)
        self.mapa.pack(fill="both", expand=True)
        self.mapa.bind("<Configure>",self.redimensionar)

    def lateral(self):
        p = self.painel
        self.abas = {}
        barra = tk.Frame(p,bg=CARD)
        barra.pack(side="bottom",fill="x")
        self.lista = tk.Listbox(barra,height=6,bg=MAPA,fg=TEXTO,bd=0,highlightthickness=0,
                                font=fonte(12),selectbackground=SELECAO,selectforeground=MINT,
                                activestyle="none",exportselection=False)
        self.lista.bind("<<ListboxSelect>>",self.ver_procura)
        scroll = ttk.Scrollbar(barra,command=self.lista.yview)
        scroll.pack(side="right",fill="y")
        self.lista.configure(yscrollcommand=scroll.set)
        self.lista.pack(fill="both",expand=True,padx=(9,0),pady=(0,4))
        lateral = ttk.Scrollbar(p,orient="horizontal",command=self.lista.xview)
        lateral.pack(side="bottom",fill="x",padx=10)
        self.lista.configure(xscrollcommand=lateral.set)
        tabs = tk.Frame(p,bg=CARD)
        tabs.pack(side="bottom",fill="x",padx=10,pady=5)
        for nome in ("Eventos","Procuras"):
            b = botao(tabs,nome,lambda n=nome:self.mudar_aba(n))
            b.pack(side="left",fill="x",expand=True,padx=2)
            self.abas[nome]=b
        self.frota = tk.Canvas(p,bg=CARD,highlightthickness=0,width=1,height=1)
        self.scroll_frota = ttk.Scrollbar(p, command=self.frota.yview)
        self.frota.configure(yscrollcommand=self.scroll_frota.set)
        self.frota.pack(fill="both",expand=True)
        self.frota.bind("<Configure>",lambda e:self.desenhar_agentes())
        self.frota.bind("<Button-1>",self.clicar_linha)
        self.frota.bind("<MouseWheel>", lambda e:self.frota.yview_scroll(-1 if e.delta>0 else 1,"units"))
        for botao_rato,d in [(4,-1),(5,1)]:
            self.frota.bind(f"<Button-{botao_rato}>",lambda e,d=d:self.frota.yview_scroll(d,"units"))

    def desenhar_agentes(self):
        if not self.missao:
            return
        c,s = self.frota,self.missao.sim
        c.delete("all")
        self.linhas = []
        w,h = c.winfo_width(),c.winfo_height()
        if w<100:
            return
        intrusos = {k:i for k,i in s.intrusos.items() if i.tempo_entrada<=s.tempo}
        altura_drone, altura_intruso = 84, 66
        total = 68 + altura_drone*len(s.drones) + altura_intruso*len(intrusos)
        if total > h:
            if not self.scroll_frota.winfo_manager():
                self.scroll_frota.pack(side="right", fill="y", before=c)
        else:
            self.scroll_frota.pack_forget()
        y=0
        def linha(x,y,t,cor=TEXTO,size=12,bold=False,anchor="w"):
            c.create_text(x,y,text=t,fill=cor,font=fonte(size,bold),anchor=anchor)
        for titulo,grupo in [("Drones",s.drones),("Intrusos",intrusos)]:
            linha(15,y+18,titulo,TEXTO,15,True)
            linha(w-16,y+18,str(len(grupo)),MUTED,13,True,"e")
            y+=34
            for k,a in grupo.items():
                dr = k in s.drones
                altura = altura_drone if dr else altura_intruso
                cor = cor_agente(s,k)
                if k==self.foco:
                    c.create_rectangle(0,y,w,y+altura,fill=SELECAO,outline="")
                self.linhas.append((y,y+altura,k))
                c.create_image(23, y+24, image=self.graficos.obter(imagem_agente(s,k), 32))
                linha(44,y+17,nome_agente(a),cor,13,True)
                m=s.movimentos.get(k)
                lugar = f"{m['origem']} → {m['destino']} · {m['tempo_restante']} p." if m else a.posicao
                linha(44,y+53,f"Alcance {a.alcance_deteccao}  ·  Velocidade {a.velocidade:g}",TEXTO,11)
                if dr:
                    if a.bem_atribuido:
                        detalhe = f"{a.bem_atribuido} · Raio {a.raio_patrulha}"
                    elif a.perfil == "sentinela":
                        detalhe = f"Posto {a.posicao_inicial}"
                    else:
                        vistos = sum(t is not None for t in s.ultima_observacao.values())
                        detalhe = f"Equipa viu {vistos}/{len(s.ultima_observacao)} nós"
                    linha(w-14,y+53,detalhe,MUTED,11,False,"e")
                    acao, destino = info_drone(s, a)
                    linha(w-14,y+17,lugar,MUTED,11,False,"e")
                    linha(44,y+35,acao,MUTED)
                    if destino is not None:
                        linha(w-14,y+35,f"Destino {destino}",MINT,12,True,"e")
                    carga = max(0,min(1,a.energia_atual/a.energia_max)) if a.energia_max else 0
                    barra = CIANO if a.estado=="a_carregar" else (VERMELHO if carga<.2 else MINT)
                    c.create_rectangle(44,y+69,w-112,y+74,fill=BORDA,outline="")
                    c.create_rectangle(44,y+69,44+(w-156)*carga,y+74,fill=barra,outline="")
                    linha(w-14,y+71,f"{a.energia_atual:g} / {a.energia_max:g}",MUTED,11,True,"e")
                else:
                    linha(w-14,y+53,f"Entrada T{a.tempo_entrada}",MUTED,11,False,"e")
                    if a.estado == "ativo":
                        linha(w-14,y+17,lugar,MUTED,11,False,"e")
                    rota = s.percursos.get(k)
                    if a.estado=="capturado":
                        acao = f"Capturado por {a.capturado_por}"
                    elif a.estado=="fugido":
                        acao = f"Fugiu por {a.posicao}"
                    elif s.exercicio_procura:
                        acao = "Alvo imóvel"
                    elif rota:
                        acao = ("Fugir por " if a.objetivo=="saida" else "Recolher em ")+rota[-1]
                    else:
                        acao="Sem rota"
                    linha(44,y+36,acao,MUTED)
                    linha(w-14,y+36,f"Bens  {len(a.bens_recolhidos)}/{a.max_bens}",OURO,11,True,"e")
                y+=altura
                c.create_line(15,y-1,w-15,y-1,fill=BORDA)
        c.configure(scrollregion=(0,0,w,max(h,y)),yscrollincrement=10)

    def clicar_linha(self,e):
        for topo,base,k in self.linhas:
            if topo <= self.frota.canvasy(e.y) < base:
                self.selecionar(k)
                return

    def selecionar(self,ident):
        self.foco = None if ident==self.foco else ident
        self.desenhar_agentes()
        self.desenhar()

    def mudar_aba(self,nome):
        self.aba=nome
        self.escolha=None
        self.atualizar_lista()
        self.desenhar()

    def atualizar_lista(self):
        self.lista.delete(0,"end")
        self.lista.xview_moveto(0)
        for n,b in self.abas.items():
            b.configure(bg=SELECAO if self.aba==n else CARD,fg=MINT if self.aba==n else MUTED)
        if self.aba=="Eventos":
            self.lista.insert("end","  00   Início da missão")
            for t,msg in self.missao.sim.registo:
                self.lista.insert("end",f"  {t:02}   {msg}")
                if msg.startswith("Proposta "):
                    self.lista.itemconfig("end",fg=OURO)
                elif any(p in msg for p in ("capturado","fugiu","recolheu","recarga","Estação ","reserva","porta ","barreira ")):
                    self.lista.itemconfig("end",fg=OURO if "recolheu" in msg else MINT)
            self.lista.see("end")
        else:
            for n,(alg,inicio,fins,nos) in enumerate(self.missao.procuras,1):
                fim = fins[0] if len(fins)==1 else f"{len(fins)} destinos"
                self.lista.insert("end",f"  {n:02}   {alg}   {inicio} → {fim}    ·    {len(nos)} nós")
            if self.missao.procuras:
                self.escolha=0
                self.lista.selection_set(0)
            else:
                self.lista.insert("end","  Sem procuras neste passo")

    def ver_procura(self,e):
        indices=self.lista.curselection()
        if self.aba=="Procuras" and indices and self.missao.procuras:
            self.escolha=indices[0]
            self.desenhar()

    def informar(self,msg):
        if not msg:
            if self.escolha is not None:
                alg,origem,_,nos=self.missao.procuras[self.escolha]
                msg=f"{alg} a partir de {origem}   ·   Números lilás indicam a ordem de expansão de {len(nos)} nós."
            elif self.foco:
                a=self.missao.sim.agente(self.foco)
                nome = nome_agente(a)
                msg=f"{nome} · Alcance {a.alcance_deteccao} · Velocidade {a.velocidade}"
                if self.foco in self.missao.sim.drones:
                    _, destino = info_drone(self.missao.sim, a)
                    if destino is not None:
                        msg += f" · Destino de patrulha {destino} (contorno verde)"
            elif self.missao.sim.proposta_barreira:
                sim = self.missao.sim
                msg = f"T{sim.proposta_barreira['tempo']} · {sim.texto_proposta()} · Apenas previsão, barreira aberta"
            else:
                msg="Roda para ampliar  ·  Arrasta para mover  ·  Botão direito repõe  ·  F11"
        self.info.configure(text=msg)

    def redimensionar(self,e):
        if self.resize:
            self.raiz.after_cancel(self.resize)
        self.resize=self.raiz.after(45,self.desenhar)

    def desenhar(self):
        if not self.missao:
            return
        self.resize=None
        procura = self.missao.procuras[self.escolha] if self.escolha is not None else None
        self.mapa.rumos = self.missao.rumos
        opcoes = {k:v.get() for k,v in self.opcoes.items()}
        if opcoes["cobertura"]:
            registo = self.missao.sim.ultima_observacao
            vistos = sum(t is not None for t in registo.values())
            self.total_cobertura.configure(text=f"Equipa · {vistos}/{len(registo)} vistos")
            self.legenda_cobertura.pack(before=self.info,fill="x",pady=(4,2))
        else:
            self.legenda_cobertura.pack_forget()
        self.mapa.desenhar(self.missao.sim,self.foco,opcoes,procura)
        self.informar("")

    def atualizar_barra(self):
        if self.missao:
            s=self.missao.sim
            self.progresso.delete("all")
            self.progresso.create_rectangle(0,0,self.progresso.winfo_width()*s.tempo/max(1,s.duracao_maxima),
                                            5,fill=MINT,outline="")
            self.tempo.configure(text=f"T {s.tempo:02} / {s.duracao_maxima}")

    def atualizar(self):
        s=self.missao.sim
        r=s.resultados()
        fim=s.terminou()
        if fim:
            self.ativo=False
        self.metricas.configure(text=f"Capturados  {r['capturados']}     Fugiram  {r['fugidos']}     Custo  {r['custo_total']:g}")
        estado = r["resultado"].upper() if fim else "EM CURSO" if self.ativo else "EM PAUSA" if s.tempo else "PRONTO"
        self.estado.configure(text="●  "+estado,fg=CORES_RESULTADO[r["resultado"]] if fim else MINT)
        self.play.configure(text="↻  Repetir" if fim else "Ⅱ  Pausa" if self.ativo else "▶  Retomar" if s.tempo else "▶  Iniciar")
        self.voltar.configure(state="normal" if s.tempo else "disabled")
        self.seguinte.configure(state="disabled" if fim else "normal")
        if self.pendente:
            self.estado.configure(text="●  APLICAR ALTERAÇÕES",fg=OURO)
            for controlo in (self.play, self.voltar, self.seguinte):
                controlo.configure(state="disabled")
        else:
            self.play.configure(state="normal")
        self.escolha=None
        self.atualizar_barra()
        self.atualizar_lista()
        self.desenhar_agentes()
        self.desenhar()

    def iniciar_personalizado(self, dados):
        # A semente usada noutro cenário alteraria as entradas escolhidas no editor.
        modo = self.modos[self.dados["modo"].get()]
        alg = self.algoritmos[self.dados["alg"].get()]
        heur = HEURISTICAS[self.dados["heur"].current()]
        self.nova((dados,modo,alg,heur,"",self.peso.get()))
        nome = "Personalizado"
        self.ficheiros[nome] = dados
        self.dados["cenario"].configure(values=list(self.ficheiros))
        self.dados["cenario"].set(nome)
        if self.semente.get():
            self.semente.set("")
            self.pendente = False
        self.aplicar.configure(bg=BOTAO,fg=TEXTO)
        # Mostrar o estado inicial durante um intervalo antes do primeiro passo.
        self.ativo = not self.missao.sim.terminou()
        self.atualizar()
        if self.ativo:
            self.timer = self.raiz.after(round(1000*self.intervalo_passo()),self.avancar)

    def carregar(self,event=None):
        self.pausar()
        v={k:w.get().strip() for k,w in self.dados.items()}
        parametros=(self.ficheiros[v["cenario"]],self.modos[v["modo"]],self.algoritmos[v["alg"]],
                    HEURISTICAS[self.dados["heur"].current()],v["seed"],self.peso.get())
        try:
            self.nova(parametros)
        except (ValueError,OSError,KeyError) as erro:
            messagebox.showerror("Configuração inválida",f"Verifica os parâmetros da simulação.\n\n{erro}")
            return
        self.aplicar.configure(bg=BOTAO,fg=TEXTO)
        self.raiz.focus_set()

    def nova(self,parametros):
        caminho,modo,alg,heur,seed,peso=parametros
        peso = validar_peso(peso) if alg == "wastar" else PESO_PADRAO
        self.missao=Missao(caminho,modo,alg,heur,int(seed) if seed else None,peso)
        self.pendente=False
        self.mapa.zoom = 1
        self.mapa.xview_moveto(0)
        self.mapa.yview_moveto(0)
        self.parametros=parametros
        self.foco=None
        self.frota.yview_moveto(0)
        self.atualizar()

    def cancelar(self):
        for ref in (self.timer,self.animacao):
            if ref:
                self.raiz.after_cancel(ref)
        self.timer=self.animacao=None

    def pausar(self):
        self.ativo=False
        self.cancelar()
        if self.missao:
            self.atualizar()

    def reiniciar(self):
        if self.pendente:
            return self.carregar()
        self.cancelar()
        self.ativo=False
        self.nova(self.parametros)

    def alternar(self):
        if self.pendente:
            return
        if self.ativo:
            self.pausar()
            return
        if self.missao.sim.terminou():
            self.reiniciar()
        self.ativo=True
        self.avancar()

    def passo(self):
        if self.pendente:
            return
        self.cancelar()
        self.ativo=False
        self.avancar()

    def recuar(self):
        if self.pendente:
            return
        self.cancelar()
        self.ativo=False
        self.missao.recuar()
        self.atualizar()

    def intervalo_passo(self):
        return 1 / float(self.velocidade.get()[:-1].replace(",","."))

    def avancar(self):
        anterior=self.missao.sim
        if not self.missao.avancar():
            self.pausar()
            return
        self.atualizar()
        intervalo=self.intervalo_passo()
        duracao=min(.48,intervalo*.68)
        inicio=monotonic()
        def animar():
            f=min(1,(monotonic()-inicio)/duracao)
            self.mapa.mover(anterior,f*f*(3-2*f))
            self.animacao=self.raiz.after(20,animar) if f<1 else None
        animar()
        if self.ativo:
            self.timer=self.raiz.after(round(intervalo*1000),self.avancar)

    def _painel_custos(self, pai, drones, fim):
        painel = tk.Frame(pai, bg=MAPA, padx=16, pady=14)
        painel.pack(side="right", fill="y", padx=(0, 20))
        topo = tk.Frame(painel, bg=MAPA)
        topo.pack(fill="x", pady=(0, 12))
        texto(topo, "Custos por drone", 15, TEXTO, True).pack(side="left")
        escolha = ttk.Combobox(topo, values=list(drones), state="readonly", width=10)
        escolha.pack(side="right", padx=(18, 0))
        escolha.set(self.foco if self.foco in drones else next(iter(drones)))
        corpo = tk.Frame(painel, bg=MAPA)
        corpo.pack(fill="x")
        corpo.columnconfigure(1, weight=1, minsize=95)

        def linha(i, nome, valor, calculo="", cor=TEXTO):
            texto(corpo, nome, 13, cor, True).grid(row=i, column=0, sticky="w", pady=6)
            texto(corpo, calculo, 12, MUTED).grid(row=i, column=1, padx=8)
            texto(corpo, valor, 13, cor, True, True).grid(row=i, column=2, sticky="e")

        def atualizar_drone(evento=None):
            for widget in corpo.winfo_children():
                widget.destroy()
            ident = escolha.get()
            d = drones[ident]
            drone = self.missao.sim.drones[ident]
            custos = d["custos"]
            linha(0, "Ativação", f"{custos['ativacao']:g}", "1 vez" if drone.foi_ativado else "Inativo")
            linha(1, "Voo", f"{custos['voo']:g}", f"{d['passos_movimento']} × {drone.custo_voo:g}")
            linha(2, "Parado", f"{custos['parado']:g}", f"{d['passos_parado']} × {drone.custo_parado:g}")
            linha(3, "Recarga", f"{custos['recarga']:g}", f"{d['recargas']} × {drone.custo_recarga:g}")
            tk.Frame(corpo, bg=BORDA, height=1).grid(row=4, columnspan=3, sticky="ew", pady=5)
            linha(5, "Custo total", f"{d['custo']:g}", cor=MINT)
            linha(6, "Energia consumida", f"{d['energia_consumida']:g}")
            linha(7, "Bateria final" if fim else "Bateria atual",
                  f"{d['energia_final']:g}/{d['energia_max']:g}", cor=CIANO)

        escolha.bind("<<ComboboxSelected>>", atualizar_drone)
        atualizar_drone()
        texto(painel, "Os passos em recarga contam como tempo parado.",
              12, MUTED, wraplength=285, justify="left").pack(anchor="w", pady=(12, 0))

    def resultados(self):
        self.pausar()
        r=self.missao.sim.resultados()
        janela=tk.Toplevel(self.raiz)
        janela.title("Resultados da missão")
        janela.configure(bg=CARD)
        janela.transient(self.raiz)
        fim = self.missao.sim.terminou()
        titulo = r["resultado"].capitalize() if fim else "Balanço parcial"
        cor = CORES_RESULTADO[r["resultado"]] if fim else MINT
        texto(janela,titulo,21,cor,True).pack(anchor="w",padx=22,pady=12)
        corpo = tk.Frame(janela, bg=CARD)
        corpo.pack(fill="both", expand=True)
        resumo = tk.Frame(corpo, bg=CARD)
        resumo.pack(side="left", fill="both", expand=True)
        if r["drones"]:
            self._painel_custos(corpo, r["drones"], fim)
        dados=[("Bens protegidos",f"{r['bens_protegidos']} / {r['total_bens']}"),
               ("Bens perdidos",r["bens_perdidos"]),("Bens com intrusos ativos",r["bens_em_posse"]),
               ("Tempo simulado",r["duracao"]),("Intrusos que já entraram",r["total_intrusos"]),
               ("Capturados",r["capturados"]),("Fugiram",r["fugidos"]),("Por resolver",r["nao_resolvidos"]),
               ("Taxa de captura",f"{r['taxa_captura']:.1%}" if r["taxa_captura"] is not None else "—"),
               ("Tempo médio até captura",r["tempo_captura_medio"]),("Custo total",r["custo_total"]),
               ("Drones usados",r["drones_usados"]),("Recargas",r["recargas"]),
               ("Valor perdido",r["valor_perdido"]),("Valor recuperado",r["valor_recuperado"]),
               ("Procuras dos drones",r["pesquisas"]),("Nós expandidos nessas procuras",r["nos_explorados"])]
        for nome,valor in dados:
            par=tk.Frame(resumo,bg=CARD)
            par.pack(fill="x",padx=22,pady=2)
            texto(par,nome,13,MUTED).pack(side="left")
            fmt="—" if valor is None else f"{valor:.2f}" if isinstance(valor,float) else str(valor)
            texto(par,fmt,13,TEXTO,True).pack(side="right",padx=(55,0))
        botao(janela,"Fechar",janela.destroy).pack(pady=14)
        janela.bind("<Escape>",lambda e:janela.destroy())
        janela.grab_set()


def abrir(cenario, modo, algoritmo, heuristica, semente, peso=PESO_PADRAO):
    caminho = Path(cenario).expanduser()
    if not caminho.is_file():
        caminho = CENARIOS.parent / caminho
    if not caminho.is_file():
        raise FileNotFoundError(f"Cenário inexistente: {cenario}")
    raiz = tk.Tk()
    Interface(raiz, caminho.resolve(), modo, algoritmo, heuristica, semente, peso)
    raiz.mainloop()
