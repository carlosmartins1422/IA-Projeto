"""Imagens da interface. Apenas Tkinter é necessário para ler as folhas PNG."""
from pathlib import Path
import tkinter as tk
from math import atan2, pi

from agentes import PERFIS_DRONES

PASTA = Path(__file__).resolve().parents[2] / "assets" / "futurista"
TAMANHOS = (18, 22, 26, 32, 38, 44, 52, 62, 76)
IMAGENS = (
    "drone", "sem_energia", "recolhedor", "oportunista",
    "bem", "recarga", "avaria", "saida",
    "porta_fechada", "porta_aberta", "barreira_ativa", "barreira_livre",
    "piso", "parede", "a_carregar", "com_bem",
    "porta_fechada_v", "porta_aberta_v", "barreira_ativa_v", "barreira_livre_v",
)


# Cada linha tem oito vistas, da direita em sentido horário.
ORIENTAVEIS = ("drone", "recolhedor", "oportunista", "com_bem")
VISTAS_INTRUSOS = ("ambicioso", "apressado", "ambicioso_com_bem", "apressado_com_bem")


def direcao(origem, destino):
    dx = destino[0] - origem[0]
    dy = destino[1] - origem[1]
    return round(atan2(dy, dx) / (pi / 4)) % 8


def imagem_agente(sim, ident):
    if ident in sim.drones:
        estado = sim.drones[ident].estado
        return estado if estado in ("sem_energia", "a_carregar") else sim.drones[ident].perfil
    intruso = sim.intrusos[ident]
    if intruso.perfil in VISTAS_INTRUSOS and intruso.bens_recolhidos:
        return intruso.perfil + "_com_bem"
    return "com_bem" if intruso.bens_recolhidos else intruso.perfil


class Graficos:
    def __init__(self, raiz):
        self.raiz = raiz
        self.folhas = {}
        self.imagens = {}

    def obter(self, nome, limite, rumo=None):
        # Escolhe o maior tamanho que cabe no espaço disponível.
        tamanho = max((n for n in TAMANHOS if n <= limite), default=TAMANHOS[0])
        pasta = PASTA
        if nome in PERFIS_DRONES:
            pasta = PASTA / "perfis"
            linha = PERFIS_DRONES.index(nome)
            coluna = 6 if rumo is None else rumo
        elif nome in VISTAS_INTRUSOS:
            pasta = PASTA / "intrusos"
            linha = VISTAS_INTRUSOS.index(nome)
            coluna = 2 if rumo is None else rumo  # vista de frente no editor e no painel
        elif nome in ORIENTAVEIS and rumo is not None:
            pasta = PASTA / "direcoes"
            linha, coluna = ORIENTAVEIS.index(nome), rumo
        else:
            linha, coluna = 0, IMAGENS.index(nome)
        chave = (pasta, tamanho, linha, coluna)
        if chave not in self.imagens:
            if (pasta, tamanho) not in self.folhas:
                ficheiro = pasta / f"{tamanho}.png"
                self.folhas[pasta, tamanho] = tk.PhotoImage(master=self.raiz, file=str(ficheiro))
            folha = self.folhas[pasta, tamanho]
            x, y = coluna * tamanho, linha * tamanho
            imagem = tk.PhotoImage(master=self.raiz, width=tamanho, height=tamanho)
            self.raiz.tk.call(imagem, "copy", folha, "-from", x, y, x+tamanho, y+tamanho)
            self.imagens[chave] = imagem
        return self.imagens[chave]
