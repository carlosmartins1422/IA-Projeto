"""Desenho do grafo e dos agentes com Tk Canvas."""
import tkinter as tk
from tkinter.font import Font
from collections import defaultdict
from math import hypot

from .graficos import direcao, imagem_agente
from .missao_gui import alcance, perigo, disposicao, grelha, posicoes, presentes, info_drone, nivel_cobertura, nome_agente

BG = "#09101c"
CARD = "#101c2c"
MAPA = "#0c1726"
BORDA = "#24364b"
TEXTO = "#e8f1fa"
MUTED = "#94aac2"
MINT = "#54e2bd"
AZUL = "#5baaff"
VERMELHO = "#ff7585"
OURO = "#ffcd67"
LARANJA = "#ff9955"
CIANO = "#54ddff"
LILAS = "#c4a0ff"
VERDE = "#76e49e"


CORES_COBERTURA = {
    "Agora": VERDE,
    "1–3": OURO,
    "4–6": LARANJA,
    "7+": "#ff5284",
    "Nunca": "#8494b0",
}


def fonte(tamanho=13, forte=False, mono=False):
    return ("DejaVu Sans Mono" if mono else "DejaVu Sans", -tamanho, "bold" if forte else "normal")


def cor_agente(sim, k):
    if k in sim.drones:
        return {"a_carregar": CIANO, "sem_energia": "#729788"}.get(sim.drones[k].estado, AZUL)
    return LARANJA if sim.intrusos[k].bens_recolhidos else VERMELHO


def caixa(c, x, y, w, h, fundo, borda, raio=7, **kw):
    r = min(raio, w/2, h/2)
    a, b = x+w, y+h
    return c.create_polygon(x+r,y,a-r,y,a,y,a,y+r,a,b-r,a,b,a-r,b,
                            x+r,b,x,b,x,b-r,x,y+r,x,y, smooth=True,
                            fill=fundo, outline=borda, **kw)


class Mapa(tk.Canvas):
    def __init__(self, pai, selecionar, informar, graficos):
        self.graficos = graficos
        super().__init__(pai, bg=MAPA, highlightthickness=0, width=1, height=1)
        self.selecionar = selecionar
        self.informar = informar
        self.pontos = {}
        self.rumos = {}
        self.obstaculos = []
        self.agentes = {}
        self.etiquetas = {}
        self.fonte_etiqueta = Font(root=self, font=fonte(10, True))
        self.zoom = 1
        self.bind("<ButtonPress-1>", self.iniciar_arrasto)
        self.bind("<B1-Motion>", self.arrastar)
        self.bind("<ButtonRelease-1>", self.clique)
        self.bind("<Button-4>", lambda e: self.ampliar(1.25, e))
        self.bind("<Button-5>", lambda e: self.ampliar(0.8, e))
        self.bind("<MouseWheel>", lambda e: self.ampliar(1.25 if e.delta > 0 else 0.8, e))
        self.bind("<Button-3>", lambda e: self.repor())
        self.bind("<Motion>", self.inspecionar)
        self.bind("<Leave>", lambda e: informar(""))

    def iniciar_arrasto(self, e):
        self.inicio = e.x, e.y
        self.arrastou = False
        self.scan_mark(e.x, e.y)

    def arrastar(self, e):
        if hypot(e.x-self.inicio[0], e.y-self.inicio[1]) > 4:
            self.arrastou = True
            self.configure(cursor="fleur")
        if self.arrastou:
            self.scan_dragto(e.x, e.y, gain=1)
            self.desenhar_eixos()

    def repor(self):
        self.zoom = 1
        self.xview_moveto(0)
        self.yview_moveto(0)
        if self.pontos:
            self.desenhar(self.sim, self.foco, self.opcoes, self.procura)

    def ampliar(self, fator, e=None):
        if not self.pontos:
            return
        zoom = min(3, max(1, self.zoom * fator))
        if zoom == self.zoom:
            return
        x, y = (e.x, e.y) if e else (self.winfo_width()/2, self.winfo_height()/2)
        # Mantém o ponto sob o cursor ao mudar a distância entre os nós.
        px = (self.canvasx(x)-self.mx) / self.zoom
        py = (self.canvasy(y)-self.my) / self.zoom
        self.zoom = zoom
        self.desenhar(self.sim, self.foco, self.opcoes, self.procura)
        self.xview_moveto((self.mx + px*zoom - x) / self.largura)
        self.yview_moveto((self.my + py*zoom - y) / self.altura)
        self.desenhar_eixos()

    def clique(self, e):
        self.configure(cursor="")
        if self.arrastou:
            return
        px, py = self.canvasx(e.x), self.canvasy(e.y)
        for k, (x, y) in reversed(list(self.agentes.items())):
            lx, ly, metade = self.etiquetas[k]
            if ((abs(x-px) <= self.raio and abs(y-py) <= self.raio)
                    or (abs(lx-px) <= metade and abs(ly-py) <= 7)):
                self.selecionar(k)
                return
        self.selecionar(None)

    def inspecionar(self, e):
        px, py = self.canvasx(e.x), self.canvasy(e.y)
        for x, y, descricao in self.obstaculos:
            if abs(x-px) < self.tam_porta/2 and abs(y-py) < self.tam_porta/2:
                self.informar(descricao)
                return
        for no, (x,y) in self.pontos.items():
            if abs(x-px) <= self.tamanho/2 and abs(y-py) <= self.tamanho/2:
                a = self.sim.ambiente
                dados = [no]
                if self.opcoes["cobertura"]:
                    ultima = self.sim.ultima_observacao[no]
                    if ultima is None:
                        dados.append("Nunca observado")
                    else:
                        idade = self.sim.tempo - ultima
                        quando = "agora" if not idade else f"há {idade} passo" + ("s" if idade > 1 else "")
                        dados.append(f"Observado em T{ultima} ({quando})")
                dados.extend(f"{k} · valor {b['valor']}" for k,b in a.bens.items()
                             if b["local"] == no and b["disponivel"])
                for k,r in a.estacoes.items():
                    if r["local"] != no:
                        continue
                    dono = next((d.id for d in self.sim.drones.values() if d.estacao_reservada == k), None)
                    estado = "indisponível" if not r["disponivel"] else ("livre" if not dono else dono)
                    dados.append(f"{k} · {estado}")
                if no in a.saidas:
                    dados.append("Saída")
                dados.extend(nome_agente(d)
                             for k,d in presentes(self.sim).items()
                             if d.posicao == no and k not in self.sim.movimentos)
                self.informar("   /   ".join(dados))
                return
        self.informar("")

    def rotulo(self, x, y, texto, cor, **kw):
        self.create_text(x,y,text=texto,fill=cor,font=fonte(11,True,True),**kw)

    def desenhar_eixos(self):
        """Manter as coordenadas nas margens visíveis, mesmo ao ampliar e arrastar."""
        self.delete("eixos")
        if not self.pontos or not self.grade:
            return
        esquerda, topo = self.canvasx(0), self.canvasy(0)
        largura, altura = self.winfo_width(), self.winfo_height()
        for i in range(self.n_colunas):
            x = self.mx + i * self.dx
            if 30 <= x - esquerda < largura:
                self.create_rectangle(x-13, topo+3, x+13, topo+21, fill=MAPA, outline="", tags="eixos")
                self.rotulo(x, topo+12, str(self.primeira_coluna+i), MUTED, tags="eixos")
        for i in range(self.n_linhas):
            y = self.my + i * self.dy
            if 22 <= y - topo < altura:
                self.create_rectangle(esquerda+8, y-9, esquerda+26, y+9, fill=MAPA, outline="", tags="eixos")
                self.rotulo(esquerda+17, y, chr(self.primeira_linha+i), MUTED, tags="eixos")

    def desenhar(self, sim, foco, opcoes, procura=None):
        self.delete("all")
        self.obstaculos = []
        self.sim, self.foco = sim, foco
        self.opcoes, self.procura = opcoes, procura
        a = sim.ambiente
        w,h = self.winfo_width(), self.winfo_height()
        if w < 100 or h < 100:
            self.pontos = {}
            return
        for x in range(12,w,24):
            for y in range(12,h,24):
                self.create_line(x,y,x+1,y,fill="#1b2b40")
        layout = disposicao(a)
        grade = self.grade = grelha(a)
        # As coordenadas podem ter outra origem, escala ou valores negativos.
        xs, ys = zip(*layout.values())
        x0, y0 = min(xs), min(ys)
        nx, ny = max(xs) - x0, max(ys) - y0
        mx,my = (68,50) if grade else (76,46)
        if grade and nx >= 10:
            mx, my = 45, 37
        margem = 40 if grade else 66
        if grade:
            # Uma grelha pode começar depois de A1 e ter linhas ou colunas vazias.
            self.primeira_coluna, self.primeira_linha = x0 + 1, ord("A") + y0
            self.n_colunas, self.n_linhas = nx + 1, ny + 1
            layout = {no: (x-x0, y-y0) for no, (x, y) in layout.items()}
        else:
            # Distribuir os nós pela janela sem depender das unidades do JSON.
            colunas, linhas = len(set(xs)), len(set(ys))
            if colunas >= 8 and linhas >= 6:
                mx, my, margem = 52, 30, 52
            layout = {no: ((x-x0) / (nx or 1) * (colunas-1),
                           (y-y0) / (ny or 1) * (linhas-1))
                      for no, (x, y) in layout.items()}
            nx, ny = colunas-1, linhas-1
        dx = max(55, (w-2*mx)/(nx or 1)) * self.zoom
        dy = max(42, (h-my-margem)/(ny or 1)) * self.zoom
        self.largura = max(w, round(2*mx+dx*nx))
        self.altura = max(h, round(my+margem+dy*ny))
        if not nx:
            mx = w/2
        if not ny:
            my = h/2
        self.mx, self.my = mx, my
        self.configure(scrollregion=(0, 0, self.largura, self.altura))
        espaco = min(dx,dy)
        self.tamanho = min(76, max(22, espaco * .51))
        self.compacto = espaco < 82
        self.raio = max(15, self.tamanho/2)
        self.tam_porta = min(52, max(18, espaco * .39))
        obter = self.graficos.obter
        self.pontos = pts = {n:(mx+px*dx,my+py*dy) for n,(px,py) in layout.items()}
        self.dx, self.dy = dx, dy
        # Um muro indica que o grafo não tem ligação entre células vizinhas.
        if grade:
            por_posicao = {p:n for n,p in layout.items()}
            for u,(col,lin) in layout.items():
                for proxima in ((col+1,lin), (col,lin+1)):
                    v = por_posicao.get(proxima)
                    if v and v not in a.grafo[u]:
                        x,y = pts[u]
                        X,Y = pts[v]
                        self.create_image((x+X)/2, (y+Y)/2, image=obter("parede", self.tam_porta))

        objetos = []
        proposta = sim.proposta_barreira
        for u, adj in a.grafo.items():
            for v, comprimento in adj.items():
                if u >= v:
                    continue
                x,y = pts[u]
                X,Y = pts[v]
                chave = frozenset((u,v))
                aberta = v in a.vizinhos(u)
                vertical = abs(Y-y) > abs(X-x)
                cx,cy = (x+X)/2,(y+Y)/2
                largura = min(20, max(8, espaco*.2))
                self.create_line(x,y,X,Y,fill="#334962",width=largura+2)
                self.create_line(x,y,X,Y,fill="#182a41",width=largura)
                tipo = None
                if chave in a.portas and not a.portas[chave]:
                    tipo = "porta_fechada"
                elif chave in a.barreiras:
                    tipo = "barreira_livre" if aberta else "barreira_ativa"
                elif chave in a.portas:
                    tipo = "porta_aberta"
                if tipo:
                    descricao = f"{u} ↔ {v}   /   {tipo.replace('_',' ').capitalize()}   /   Custo {comprimento}"
                    if tipo == "barreira_ativa":
                        descricao += "   /   Só drones"
                    elif tipo == "porta_fechada":
                        descricao += "   /   Sem passagem"
                    if proposta and chave == frozenset((proposta["origem"], proposta["destino"])):
                        raio = self.tam_porta / 2 + 3
                        self.create_oval(cx-raio, cy-raio, cx+raio, cy+raio,
                                         outline=OURO, width=3, dash=(5, 3), tags="proposta")
                        descricao += "   /   " + sim.texto_proposta()
                    bloqueio = a.barreiras_temporarias.get(chave)
                    if bloqueio:
                        descricao += f"   /   {bloqueio['drone']} até T {bloqueio['fim']}"
                    self.obstaculos.append((cx, cy, descricao))
                    if not vertical:
                        tipo += "_v"
                    objetos.append((cx,cy,tipo))
                if opcoes["custos"]:
                    cor = (VERDE if aberta else VERMELHO) if tipo else MUTED
                    if tipo:
                        distancia = self.tam_porta/2 + 6
                        if vertical:
                            cx += distancia
                        else:
                            cy += distancia
                    elif not grade and (colunas >= 8 or sim.exercicio_procura) and x == X:
                        # O nome do nó superior ocupa o centro da ligação vertical.
                        cx += 21
                    self.create_oval(cx-8,cy-8,cx+8,cy+8,fill=MAPA,outline="")
                    self.rotulo(cx,cy,str(comprimento),cor)

        # As rotas mostram apenas os passos que o motor já planeou.
        ativos = presentes(sim)
        if opcoes["rotas"]:
            for k, agente in ativos.items():
                if foco and k != foco:
                    continue
                caminho = [agente.posicao] + sim.percursos.get(k,[])
                for u,v in zip(caminho,caminho[1:]):
                    x,y = pts[u]
                    X,Y = pts[v]
                    d = hypot(X-x,Y-y) or 1
                    ux,uy = (X-x)/d,(Y-y)/d
                    offset = 9 if k in sim.drones else -9
                    self.create_line(x-uy*offset,y+ux*offset,
                                     X-ux*19-uy*offset,Y-uy*19+ux*offset,
                                     fill=cor_agente(sim,k),width=2,dash=(5,3),arrow="last")
        for x,y,tipo in objetos:
            self.create_image(x, y, image=obter(tipo, self.tam_porta))
        visao, risco = set(),set()
        for k in ativos:
            if foco and k != foco:
                continue
            if opcoes["alcance"] and (k in sim.drones or foco):
                visao.update(alcance(sim,k))
            if opcoes["perigo"]:
                risco.update(perigo(sim,k))
        bens = {b["local"] for b in a.bens.values() if b["disponivel"]}
        ocupados = {ag.posicao for k, ag in ativos.items() if k not in sim.movimentos}
        self.bens_laterais = bens & (ocupados | set(a.saidas) | {r["local"] for r in a.estacoes.values()})
        postos = {r["local"]:r for r in a.estacoes.values()}
        destino_patrulha = None
        if foco in sim.drones and not procura:
            _, destino_patrulha = info_drone(sim, sim.drones[foco])
        for no,(x,y) in pts.items():
            fundo,borda = "#14263a","#394f69"
            if no in visao:
                fundo,borda = "#153651",AZUL
            if no in risco:
                fundo,borda = "#492639",VERMELHO
            if no in visao and no in risco:
                borda = AZUL
            r = self.tamanho/2
            if no in visao or no in risco:
                caixa(self,x-r-3,y-r-3,2*r+6,2*r+6,fundo,borda,7,width=2)
            self.create_image(x, y, image=obter("piso", self.tamanho))
            if opcoes["cobertura"]:
                # Faixa interior para manter visíveis o alcance, o perigo e o destino.
                nivel = nivel_cobertura(sim.tempo, sim.ultima_observacao[no])
                caixa(self,x-r+1,y-r+1,2*r-2,2*r-2,"",CORES_COBERTURA[nivel],7,
                      width=3 if self.compacto else 5,tags="cobertura")
            tipo = None
            if no in a.saidas:
                tipo = "saida"
            elif no in bens and no not in self.bens_laterais:
                tipo = "bem"
            elif no in postos:
                tipo = "recarga" if postos[no]["disponivel"] else "avaria"
            if tipo:
                self.create_image(x, y, image=obter(tipo, self.tamanho*.85))
            if no == destino_patrulha:
                caixa(self,x-r-6,y-r-6,2*r+12,2*r+12,"",MINT,8,
                      width=2,tags="destino_patrulha")
            if not grade:
                self.rotulo(x,y+r+12,no,TEXTO)
        if procura:
            for i,no in enumerate(procura[3],1):
                x,y = pts[no]
                cx = x + min(self.raio+9, dx/2)
                caixa(self,cx-13,y-25,26,16,LILAS,LILAS,5)
                self.rotulo(cx,y-17,str(i),BG)
        self.desenhar_eixos()
        self.mover(None,1)

    def mover(self, anterior, fracao):
        if not self.pontos:
            return
        self.delete("movel")
        sim,pts = self.sim,self.pontos
        atuais = posicoes(sim,pts)
        antes = posicoes(anterior,pts) if anterior else {}
        especiais = {}
        for k,i in sim.intrusos.items():
            if i.tempo_resolucao == sim.tempo:
                if k in sim.capturas_nas_arestas:
                    u,v = sim.capturas_nas_arestas[k]
                    lugar = tuple((a+b)/2 for a,b in zip(pts[u],pts[v]))
                else:
                    lugar = pts[i.posicao]
                especiais[lugar] = ("CAPT",VERDE) if i.estado=="capturado" else ("FUGA",VERMELHO)
                if fracao < 1:
                    atuais[k] = lugar
            elif getattr(i,"tempo_recolha",None) == sim.tempo:
                especiais[pts[i.posicao]] = ("RECL",OURO)
        grupos = defaultdict(list)
        self.agentes = {}
        self.etiquetas = {}
        for k,(x,y) in atuais.items():
            a,b = antes.get(k,(x,y))
            ponto = (round(a+(x-a)*fracao,2),round(b+(y-b)*fracao,2))
            grupos[ponto].append(k)
        for (x,y),ids in grupos.items():
            for j,k in enumerate(ids):
                colunas = min(2,len(ids))
                linhas = (len(ids)+1)//2
                tamanho = self.tamanho if len(ids)==1 else min(38,self.tamanho*.8)
                cx = x + (j%2-(colunas-1)/2)*max(31,tamanho+3)
                cy = y + (j//2-(linhas-1)/2)*(tamanho+10)
                self.agentes[k] = cx,cy
                cor = cor_agente(sim,k)
                r = tamanho/2
                if k==self.foco:
                    self.create_oval(cx-r-4,cy-r-4,cx+r+4,cy+r+4,outline=TEXTO,width=2,tags="movel")
                rumo = None
                if k in self.rumos:
                    u, v = self.rumos[k]
                    rumo = direcao(pts[u], pts[v])
                imagem = self.graficos.obter(imagem_agente(sim,k), tamanho, rumo)
                self.create_image(cx,cy,image=imagem,tags="movel")
                nome = nome_agente(sim.agente(k))
                metade = max(14, self.fonte_etiqueta.measure(nome)/2 + 5)
                lx = max(metade+1, min(self.largura-metade-1, cx))
                # Alternar entre baixo e cima quando dois agentes estão próximos.
                distancia = imagem.height()/2 + 6
                if not self.grade:
                    distancia = r + 26
                baixo, cima = cy + distancia, cy - distancia
                for ly in (baixo, cima, baixo+16, cima-16):
                    if 8 <= ly <= self.altura-8 and all(
                        abs(ly-ey) >= 16 or abs(lx-ex) >= metade+em+2
                        for ex,ey,em in self.etiquetas.values()
                    ):
                        break
                if sim.exercicio_procura and k in sim.drones:
                    # Manter livre a ligação vertical por baixo do drone.
                    lx = cx - r - metade - 5 if cx > 2*metade+r+5 else cx + r + metade + 5
                    ly = cy
                ly = max(8, min(self.altura-8, ly))
                self.etiquetas[k] = lx, ly, metade
                caixa(self,lx-metade,ly-7,2*metade,14,BG,cor,4,tags="movel")
                self.create_text(lx,ly,text=nome,font=self.fonte_etiqueta,fill=cor,tags="movel")
        # Um agente ou uma saída pode tapar o bem que ficou no nó da captura.
        for no in self.bens_laterais:
            x, y = pts[no]
            self.create_image(x-self.raio, y-9, image=self.graficos.obter("bem",18), tags="movel")
        for posto in sim.ambiente.estacoes.values():
            if not posto["disponivel"]:
                x, y = pts[posto["local"]]
                if (x, y) in grupos:
                    self.create_image(x+self.raio, y-9, image=self.graficos.obter("avaria",18), tags="movel")
        if fracao >= 1:
            for (x,y),(texto,cor) in especiais.items():
                if (x,y) in grupos:
                    x += self.raio+19 if x+self.raio+42 < self.largura else -self.raio-19
                    if self.compacto:
                        y -= 13
                caixa(self,x-21,y-8,42,16,cor,cor,4,tags="movel")
                self.rotulo(x,y, texto,BG,tags="movel")
        self.tag_raise("eixos")
