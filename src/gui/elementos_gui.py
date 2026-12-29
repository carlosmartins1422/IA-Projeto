"""Elementos do mapa e atribuições do rascunho do criador de cenários."""
import tkinter as tk
from tkinter import ttk
from math import isfinite

from .mapa_gui import CARD, MAPA, MINT, MUTED, TEXTO, VERMELHO, fonte


class Elementos:
    def __init__(self):
        self.bens = {}
        self.saidas = []
        self.recargas = {}
        self.atribuicoes = {}

    def colocar(self, tipo, no, valor="100"):
        if tipo == "Remover":
            bem = self.bens.pop(no, None)
            if bem:
                self.atribuicoes = {d:b for d,b in self.atribuicoes.items() if b != bem["id"]}
            self.recargas.pop(no, None)
            if no in self.saidas:
                self.saidas.remove(no)
            return
        if tipo not in ("Bem", "Saída", "Recarga"):
            raise ValueError("Escolhe um elemento do mapa.")
        if tipo == "Bem":
            try:
                valor = float(str(valor).strip().replace(",", "."))
            except ValueError:
                raise ValueError("Indica o valor do bem.") from None
            if not isfinite(valor) or valor < 0:
                raise ValueError("O valor do bem não pode ser negativo ou infinito.")
            if valor.is_integer():
                valor = int(valor)
            if no in self.bens:
                self.bens[no]["valor"] = valor
                return
        if no in self.bens or no in self.saidas or no in self.recargas:
            raise ValueError("Remove primeiro o elemento que está neste nó.")
        if tipo == "Saída":
            self.saidas.append(no)
            return
        colecao, prefixo = (self.bens, "BEM") if tipo == "Bem" else (self.recargas, "R")
        usados = {item["id"] for item in colecao.values()}
        numero = 1
        while f"{prefixo}{numero}" in usados:
            numero += 1
        extra = {"valor": valor} if tipo == "Bem" else {"disponivel": True}
        colecao[no] = dict(id=f"{prefixo}{numero}", local=no, **extra)

    def aplicar(self, ambiente):
        ambiente.bens.clear()
        ambiente.saidas.clear()
        ambiente.estacoes.clear()
        for b in self.bens.values():
            ambiente.adicionar_bem(b["id"], b["local"], b["valor"])
        for no in self.saidas:
            ambiente.adicionar_saida(no)
        for r in self.recargas.values():
            ambiente.adicionar_estacao(r["id"], r["local"])

    def validar(self, drones):
        if not self.bens:
            raise ValueError("Coloca pelo menos um bem no mapa.")
        if not self.saidas:
            raise ValueError("Coloca pelo menos uma saída no mapa.")
        ids = {b["id"] for b in self.bens.values()}
        resultado = []
        for drone in drones:
            d = drone.copy()
            d.pop("bem_atribuido", None)
            if d["perfil"] in ("guarda", "perimetral"):
                bem = self.atribuicoes.get(d["id"])
                if bem not in ids:
                    raise ValueError(f"Escolhe o bem a proteger pelo {d['id']}.")
                d["bem_atribuido"] = bem
            resultado.append(d)
        return resultado


class PainelElementos(tk.Frame):
    def __init__(self, pai, vista):
        super().__init__(pai, bg=CARD)
        self.vista = vista
        self.tipo = tk.StringVar(self, "Bem")
        def legenda(nome, cor=TEXTO):
            w = tk.Label(self,text=nome,bg=CARD,fg=cor,font=fonte(12,True),
                         wraplength=230,justify="left")
            w.pack(anchor="w",padx=12,pady=5)
            return w

        legenda("Seleciona e clica num nó", MINT)
        barra = tk.Frame(self,bg=CARD)
        barra.pack(fill="x",padx=10)
        for i, nome in enumerate(("Bem","Saída","Recarga","Remover")):
            barra.columnconfigure(i%2,weight=1,uniform="opcao")
            tk.Radiobutton(barra,text=nome,variable=self.tipo,value=nome,
                           font=fonte(12,True),indicatoron=False,relief="flat",offrelief="flat",
                           bg=MAPA,fg=TEXTO,selectcolor="#186458",activebackground="#186458",
                           activeforeground=TEXTO,cursor="hand2",bd=0,pady=9,
                           command=self.ferramenta).grid(row=i//2,column=i%2,sticky="ew",padx=2,pady=2)
        linha = tk.Frame(self,bg=CARD)
        linha.pack(fill="x",padx=12,pady=8)
        tk.Label(linha,text="Valor do bem",bg=CARD,fg=TEXTO,font=fonte(12)).pack(side="left")
        self.valor = tk.Entry(linha,width=9,bg=MAPA,fg=TEXTO,insertbackground=TEXTO,
                              disabledbackground=CARD,justify="center",relief="flat",font=fonte(13))
        self.valor.insert(0,"100")
        self.valor.pack(side="right",ipady=5)
        self.resumo = legenda("", MUTED)
        self.instrucao = legenda("", MUTED)
        self.titulo = legenda("Bens a proteger", MINT)
        self.drone = ttk.Combobox(self,state="readonly",font=fonte(12))
        self.bem = ttk.Combobox(self,state="readonly",font=fonte(12))
        for campo in (self.drone, self.bem):
            campo.pack(fill="x",padx=12,pady=3)
        self.drone.bind("<<ComboboxSelected>>", self.selecionar_drone)
        self.bem.bind("<<ComboboxSelected>>", self.atribuir)
        self.erro = legenda("", VERMELHO)

    def abrir(self, elementos, drones, intrusos):
        self.dados = elementos
        self.protetores = [d for d in drones if d["perfil"] in ("guarda","perimetral")]
        self.drone.configure(values=[f"{d['id']} - {d['perfil'].capitalize()}" for d in self.protetores])
        if self.protetores:
            self.drone.current(0)
        else:
            self.drone.set("Sem Guardas ou Perimetrais")
        self.vista.selecionar_no = self.colocar
        self.vista.editar_elementos = True
        self.vista.marcar(drones + intrusos)
        self.ferramenta()
        self.atualizar()

    def ferramenta(self):
        bem = self.tipo.get() == "Bem"
        self.valor.configure(state="normal" if bem else "disabled")
        dicas = {"Bem": "Clica num bem para atualizar o valor.",
                 "Saída": "Coloca pelo menos uma saída.",
                 "Recarga": "As estações de recarga são opcionais.",
                 "Remover": "Remover um bem também desfaz as suas atribuições."}
        self.instrucao.configure(text=dicas[self.tipo.get()])
        self.erro.configure(text="")

    def colocar(self, no):
        try:
            self.dados.colocar(self.tipo.get(), no, self.valor.get())
        except ValueError as exc:
            self.erro.configure(text=str(exc))
            return
        self.atualizar()

    def atualizar(self):
        e = self.dados
        e.aplicar(self.vista.sim.ambiente)
        self.vista.desenhar(self.vista.sim,None,self.vista.opcoes)
        self.resumo.configure(text=f"Bens {len(e.bens)}  ·  Saídas {len(e.saidas)}  ·  Recargas {len(e.recargas)}")
        self.opcoes = {f"{b['id']} · {no}": b["id"] for no,b in e.bens.items()}
        self.bem.configure(values=list(self.opcoes),state="readonly" if self.protetores and self.opcoes else "disabled")
        self.selecionar_drone()

    def selecionar_drone(self, event=None):
        self.erro.configure(text="")
        feitos = sum(d["id"] in self.dados.atribuicoes for d in self.protetores)
        self.titulo.configure(text=f"Atribuições  {feitos}/{len(self.protetores)}")
        if not self.protetores:
            self.bem.set("")
            return
        ident = self.protetores[self.drone.current()]["id"]
        selecionado = self.dados.atribuicoes.get(ident)
        self.bem.set(next((nome for nome,b in self.opcoes.items() if b == selecionado),
                          "Escolhe um bem" if self.opcoes else "Coloca um bem no mapa"))

    def atribuir(self, event):
        ident = self.protetores[self.drone.current()]["id"]
        self.dados.atribuicoes[ident] = self.opcoes[self.bem.get()]
        self.selecionar_drone()


class ResumoCenario(tk.Frame):
    """Revisão sem alterar o mapa ou iniciar a missão."""
    def __init__(self, pai):
        super().__init__(pai, bg=CARD)
        barra = ttk.Scrollbar(self)
        barra.pack(side="right",fill="y")
        self.texto = tk.Text(self, bg=CARD, fg=TEXTO, font=fonte(12), wrap="word",
                             relief="flat", padx=12, pady=8, highlightthickness=0,
                             yscrollcommand=barra.set, cursor="arrow", spacing3=3)
        self.texto.pack(fill="both",expand=True)
        barra.configure(command=self.texto.yview)
        self.texto.tag_configure("titulo", foreground=MINT, font=fonte(13,True), spacing1=6)
        self.texto.tag_configure("nota", foreground=MUTED, font=fonte(11))
        for tecla, sentido in (("<Button-4>",-1), ("<Button-5>",1)):
            self.texto.bind(tecla,lambda e,d=sentido: self.texto.yview_scroll(d,"units"))

    def mostrar(self, dados, procura):
        self.dados = dados
        t = self.texto
        t.configure(state="normal")
        t.delete("1.0","end")
        def linha(texto, estilo=""):
            t.insert("end",texto+"\n",estilo)

        linha("Simulação", "titulo")
        linha(procura)
        linha(f"Até T{dados['parametros']['duracao_maxima']} · Sem sorteio de entradas", "nota")
        for grupo in ("drones", "intrusos"):
            linha(f"{grupo.capitalize()} · {len(dados[grupo])}", "titulo")
            for a in dados[grupo]:
                linha(f"{a['id']} - {a['perfil'].capitalize()} · {a['posicao']}")
                linha(f"Velocidade {a['velocidade']} · Alcance {a['alcance_deteccao']}", "nota")
                if grupo == "intrusos":
                    linha(f"Entrada em T{a['tempo_entrada']}", "nota")
                else:
                    linha(f"Bateria {a['energia_atual']}/{a['energia_max']}", "nota")
                    if "bem_atribuido" in a:
                        linha(f"Protege {a['bem_atribuido']} · Raio {a['raio_patrulha']}", "nota")
        linha("Bens", "titulo")
        for b in dados["bens"]:
            linha(f"{b['id']} · {b['local']} · Valor {b['valor']}")
        linha("Saídas", "titulo")
        linha(", ".join(dados["saidas"]))
        linha("Recargas", "titulo")
        linha(", ".join(r["local"] for r in dados["recargas"]) or "Sem estações")
        t.configure(state="disabled")
        t.yview_moveto(0)
