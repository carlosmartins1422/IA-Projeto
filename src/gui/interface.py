"""OmniGuard · simulador gráfico. Executar com python3 src/main.py --gui."""
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from time import monotonic

from configuracao import HEURISTICAS, ALGORITMOS, INFORMADOS

from .mapa_gui import (Mapa, fonte, BG, CARD, MAPA, BORDA, TEXTO, MUTED,
                      MINT, AZUL, VERMELHO, OURO, CIANO, VERDE, LILAS, cor_agente, CORES_COBERTURA)
from .graficos import Graficos, imagem_agente
from .missao_gui import Missao, CENARIOS, cenarios, presentes, info_drone, nome_agente

BOTAO = "#20334b"
SELECAO = "#1b3947"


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
    def __init__(self, raiz, caminho, modo, algoritmo, heuristica, semente):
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
        self.aba = "Eventos"
        self.opcoes = {}
        self.dados = {}
        self.velocidade = tk.StringVar(value="1×")
        self.graficos = Graficos(raiz)
        self.estilo()
        self.cabecalho()
        self.configuracao(caminho, modo, algoritmo, heuristica, semente)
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
        self.nova((caminho, modo, algoritmo, heuristica, self.semente.get()))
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

    def configuracao(self, caminho, modo, algoritmo, heuristica, semente):
        barra = tk.Frame(self.raiz,bg=CARD)
        barra.pack(fill="x",padx=16,pady=(0,11))
        self.ficheiros = {}
        for p in cenarios():
            nome = p.stem.replace("_"," ").replace("dinamicoArestasValor1","arestas unitárias")
            if p.parent != CENARIOS:
                nome = "Exp. · " + nome
            if nome in self.ficheiros:
                nome = str(p.relative_to(CENARIOS))
            self.ficheiros[nome] = p
        if caminho not in self.ficheiros.values():
            self.ficheiros[str(caminho)] = caminho
        indice_cenario = list(self.ficheiros.values()).index(caminho)
        self.modos = {"Cooperativa": "cooperativa", "Direta": "direta",
                      "Coop. + barreiras": "barreiras"}
        self.algoritmos = {nome: chave for chave, nome in ALGORITMOS.items()}
        configs = [
            ("cenario","Cenário",list(self.ficheiros),indice_cenario,3),
            ("modo","Estratégia",list(self.modos),list(self.modos.values()).index(modo),2),
            ("alg","Algoritmo",list(self.algoritmos),list(ALGORITMOS).index(algoritmo),2),
            ("heur","Heurística",["Referência","Obstáculos","Risco"],HEURISTICAS.index(heuristica),2),
            ("seed","Semente",None,0,1)]
        for col,(chave,titulo,valores,indice,peso) in enumerate(configs):
            barra.columnconfigure(col,weight=peso)
            texto(barra,titulo,11,MUTED,True).grid(row=0,column=col,sticky="w",padx=(12,0),pady=(8,4))
            if valores:
                w = ttk.Combobox(barra,values=valores,state="readonly",font=fonte(13),width=6*peso)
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
        if algoritmo not in INFORMADOS:
            self.dados["heur"].configure(state="disabled")
        self.aplicar = botao(barra,"Aplicar",self.carregar,largura=9)
        self.aplicar.grid(row=1,column=5,padx=12,pady=(0,11),sticky="ns")

    def configurou(self,event=None):
        self.pendente = True
        self.pausar()
        self.dados["heur"].configure(state="disabled" if self.algoritmos[self.dados["alg"].get()] not in INFORMADOS else "readonly")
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
        altura_intruso = min(68, max(49, (h-70-66*len(s.drones))//max(1,len(intrusos))))
        y=0
        def linha(x,y,t,cor=TEXTO,size=12,bold=False,anchor="w"):
            c.create_text(x,y,text=t,fill=cor,font=fonte(size,bold),anchor=anchor)
        for titulo,grupo in [("Drones",s.drones),("Intrusos",intrusos)]:
            linha(15,y+18,titulo,TEXTO,15,True)
            linha(w-16,y+18,str(len(grupo)),MUTED,13,True,"e")
            y+=34
            for k,a in grupo.items():
                dr = k in s.drones
                altura = 66 if dr else altura_intruso
                cor = cor_agente(s,k)
                if k==self.foco:
                    c.create_rectangle(0,y,w,y+altura,fill=SELECAO,outline="")
                self.linhas.append((y,y+altura,k))
                c.create_image(23, y+24, image=self.graficos.obter(imagem_agente(s,k), 32))
                linha(44,y+17,nome_agente(a),cor,13,True)
                m=s.movimentos.get(k)
                lugar = f"{m['origem']} → {m['destino']} · {m['tempo_restante']} p." if m else a.posicao
                if dr:
                    acao, destino = info_drone(s, a)
                    linha(w-14,y+17,lugar,MUTED,11,False,"e")
                    linha(44,y+35,acao,MUTED)
                    if destino is not None:
                        linha(w-14,y+35,f"Destino {destino}",MINT,12,True,"e")
                    carga = max(0,min(1,a.energia_atual/a.energia_max)) if a.energia_max else 0
                    barra = CIANO if a.estado=="a_carregar" else (VERMELHO if carga<.2 else MINT)
                    c.create_rectangle(44,y+51,w-112,y+56,fill=BORDA,outline="")
                    c.create_rectangle(44,y+51,44+(w-156)*carga,y+56,fill=barra,outline="")
                    linha(w-14,y+53,f"{a.energia_atual:g} / {a.energia_max:g}",MUTED,11,True,"e")
                else:
                    if a.estado == "ativo":
                        linha(w-14,y+17,lugar,MUTED,11,False,"e")
                    rota = s.percursos.get(k)
                    if a.estado=="capturado":
                        acao = f"Capturado por {a.capturado_por}"
                    elif a.estado=="fugido":
                        acao = f"Fugiu por {a.posicao}"
                    elif rota:
                        acao = ("Fugir por " if a.objetivo=="saida" else "Recolher em ")+rota[-1]
                    else:
                        acao="Sem rota"
                    linha(44,y+36,acao,MUTED)
                    linha(w-14,y+36,f"Bens  {len(a.bens_recolhidos)}/{a.max_bens}",OURO,11,True,"e")
                y+=altura
                c.create_line(15,y-1,w-15,y-1,fill=BORDA)
        c.configure(scrollregion=(0,0,w,max(h,y+2)),yscrollincrement=20)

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
        self.estado.configure(text="●  "+estado,fg=OURO if fim else MINT)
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

    def carregar(self,event=None):
        self.pausar()
        v={k:w.get().strip() for k,w in self.dados.items()}
        parametros=(self.ficheiros[v["cenario"]],self.modos[v["modo"]],self.algoritmos[v["alg"]],
                    HEURISTICAS[self.dados["heur"].current()],v["seed"])
        try:
            self.nova(parametros)
        except (ValueError,OSError,KeyError) as erro:
            messagebox.showerror("Configuração inválida",f"Verifica o cenário e usa uma semente inteira ou vazia.\n\n{erro}")
            return
        self.aplicar.configure(bg=BOTAO,fg=TEXTO)
        self.raiz.focus_set()

    def nova(self,parametros):
        caminho,modo,alg,heur,seed=parametros
        self.missao=Missao(caminho,modo,alg,heur,int(seed) if seed else None)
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

    def avancar(self):
        anterior=self.missao.sim
        if not self.missao.avancar():
            self.pausar()
            return
        self.atualizar()
        intervalo=1 / float(self.velocidade.get()[:-1].replace(",","."))
        duracao=min(.48,intervalo*.68)
        inicio=monotonic()
        def animar():
            f=min(1,(monotonic()-inicio)/duracao)
            self.mapa.mover(anterior,f*f*(3-2*f))
            self.animacao=self.raiz.after(20,animar) if f<1 else None
        animar()
        if self.ativo:
            self.timer=self.raiz.after(round(intervalo*1000),self.avancar)

    def resultados(self):
        self.pausar()
        r=self.missao.sim.resultados()
        janela=tk.Toplevel(self.raiz)
        janela.title("Resultados da missão")
        janela.configure(bg=CARD)
        janela.transient(self.raiz)
        titulo = r["resultado"].capitalize() if self.missao.sim.terminou() else "Balanço parcial"
        texto(janela,titulo,21,MINT,True).pack(anchor="w",padx=22,pady=16)
        dados=[("Tempo simulado",r["duracao"]),("Intrusos que já entraram",r["total_intrusos"]),
               ("Capturados",r["capturados"]),("Fugiram",r["fugidos"]),("Por resolver",r["nao_resolvidos"]),
               ("Taxa de captura",f"{r['taxa_captura']:.1%}" if r["taxa_captura"] is not None else "—"),
               ("Tempo médio até captura",r["tempo_captura_medio"]),("Custo total",r["custo_total"]),
               ("Drones usados",r["drones_usados"]),("Recargas",r["recargas"]),
               ("Valor perdido",r["valor_perdido"]),("Valor recuperado",r["valor_recuperado"]),
               ("Procuras dos drones",r["pesquisas"]),("Nós expandidos nessas procuras",r["nos_explorados"])]
        for nome,valor in dados:
            par=tk.Frame(janela,bg=CARD)
            par.pack(fill="x",padx=22,pady=4)
            texto(par,nome,13,MUTED).pack(side="left")
            fmt="—" if valor is None else f"{valor:.2f}" if isinstance(valor,float) else str(valor)
            texto(par,fmt,13,TEXTO,True).pack(side="right",padx=(55,0))
        botao(janela,"Fechar",janela.destroy).pack(pady=14)
        janela.bind("<Escape>",lambda e:janela.destroy())
        janela.grab_set()


def abrir(cenario, modo, algoritmo, heuristica, semente):
    caminho = Path(cenario).expanduser()
    if not caminho.is_file():
        caminho = CENARIOS.parent / caminho
    if not caminho.is_file():
        raise FileNotFoundError(f"Cenário inexistente: {cenario}")
    raiz = tk.Tk()
    Interface(raiz, caminho.resolve(), modo, algoritmo, heuristica, semente)
    raiz.mainloop()
