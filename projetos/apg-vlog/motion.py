#!/usr/bin/env python3
"""Motion das prints do WhatsApp na cena da dúvida + desfoque orgânico sob a legenda.

Lê tmp/junto.mp4 + tmp/timeline.json → escreve tmp/junto_fx.mp4 (mesmo áudio).
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BASE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1080, 1920, 30
CARD_W = 780
RAIO = 46
LEG_Y0, LEG_Y1 = 1215, 1470          # faixa de desfoque atrás da legenda
TL = json.load(open(f"{BASE}/tmp/timeline.json"))
DUR = TL["duracao"]


# ---------------------------------------------------------------- tempos
def achar(seg, palavra):
    for w in TL["segmentos"][seg]["palavras"]:
        if w["w"].lower().strip(",.?") == palavra:
            return w["ini"]
    raise SystemExit(f"palavra {palavra} não achada no segmento {seg}")


T_A = achar(8, "sem") - 0.20                     # "Sem APG, eu perguntava no grupo..."
T_B = TL["segmentos"][9]["palavras"][0]["ini"] - 0.12   # "Com APG, eu mando mensagem pro mentor..."
T_FIM = DUR - 0.05
FX_INI, FX_FIM = T_A - 0.05, T_FIM


# ---------------------------------------------------------------- easing
def clamp(x):
    return max(0.0, min(1.0, x))


def out_cubic(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def in_out(x):
    x = clamp(x)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def out_back(x, s=1.4):
    x = clamp(x)
    return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2


# ---------------------------------------------------------------- cartões
def mascara_arredondada(w, h, r):
    m = Image.new("L", (w * 2, h * 2), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), r * 2, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def sombra(w, h, r, blur=38, alpha=0.38, pad=90):
    s = Image.new("L", (w + 2 * pad, h + 2 * pad), 0)
    ImageDraw.Draw(s).rounded_rectangle((pad, pad, pad + w, pad + h), r, fill=int(255 * alpha))
    return s.filter(ImageFilter.GaussianBlur(blur)), pad


grupos = Image.open(f"{BASE}/assets/print_grupos.jpg").convert("RGB")      # 900x1600
mentoria = Image.open(f"{BASE}/assets/print_mentoria.jpg").convert("RGB")  # 900x1600
ESC = CARD_W / grupos.width
FUNDO = grupos.getpixel((450, 1590))

# Cartão A: janela que rola sobre a lista de grupos
JAN_H_SRC = 1110                       # altura de origem visível
CARD_A_H = int(JAN_H_SRC * ESC)
LINHAS_A = [340, 490, 637, 783, 928, 1068, 1205, 1340, 1470, 1600]
grupos_s = grupos.resize((CARD_W, int(grupos.height * ESC)), Image.LANCZOS)
fundo_lista = Image.new("RGB", grupos_s.size, FUNDO)
fundo_lista.paste(grupos_s.crop((0, 0, CARD_W, int(LINHAS_A[0] * ESC))), (0, 0))
linhas_a = [(int(a * ESC), grupos_s.crop((0, int(a * ESC), CARD_W, int(b * ESC))))
            for a, b in zip(LINHAS_A, LINHAS_A[1:])]

# Cartão B: cabeçalho + conversa da PG Mentoria (sem a barra de status), maior e mais baixo
CARD_B_W = 900
ESC_B = CARD_B_W / mentoria.width
TOPO_SRC_B, CROP_B = 100, 478
CARD_B_H = int((CROP_B - TOPO_SRC_B) * ESC_B)
mentoria_s = mentoria.crop((0, TOPO_SRC_B, 900, CROP_B)).resize((CARD_B_W, CARD_B_H), Image.LANCZOS)
LINHA_B = (int((325 - TOPO_SRC_B) * ESC_B), int((472 - TOPO_SRC_B) * ESC_B))
fundo_b = mentoria_s.copy()
ImageDraw.Draw(fundo_b).rectangle((0, LINHA_B[0], CARD_B_W, LINHA_B[1]), fill=FUNDO)
linha_b = mentoria_s.crop((0, LINHA_B[0], CARD_B_W, LINHA_B[1]))

MASK_A = mascara_arredondada(CARD_W, CARD_A_H, RAIO)
MASK_B = mascara_arredondada(CARD_B_W, CARD_B_H, RAIO)
SOMBRA_A, PAD = sombra(CARD_W, CARD_A_H, RAIO)
SOMBRA_B, _ = sombra(CARD_B_W, CARD_B_H, RAIO)

TOPO_A = 225
TOPO_B = 700


def card_a(t):
    """Imagem do cartão A no tempo t (relativo à entrada)."""
    img = fundo_lista.copy()
    for i, (y, faixa) in enumerate(linhas_a):
        p = out_cubic((t - 0.25 - i * 0.075) / 0.38)
        if p <= 0:
            continue
        dx = int((1 - p) * 70)
        a = Image.new("L", faixa.size, int(255 * p))
        bg = img.crop((0, y, CARD_W, y + faixa.height))
        bg.paste(faixa, (dx, 0), a)
        img.paste(bg, (0, y))
    # rolagem suave mostrando a quantidade de grupos
    dur_a = T_B - T_A
    rol = in_out((t - 1.0) / max(0.5, dur_a - 1.3))
    y0 = int(rol * (img.height - CARD_A_H))
    return img.crop((0, y0, CARD_W, y0 + CARD_A_H))


def card_b(t):
    img = fundo_b.copy()
    p = out_cubic((t - 0.30) / 0.42)
    if p > 0:
        dx = int((1 - p) * 90)
        a = Image.new("L", linha_b.size, int(255 * p))
        bg = img.crop((0, LINHA_B[0], CARD_B_W, LINHA_B[1]))
        bg.paste(linha_b, (dx, 0), a)
        # brilho verde suave passando pela conversa (destaque)
        g = math.exp(-((t - 0.95) / 0.35) ** 2) * 0.22
        if g > 0.01:
            verde = Image.new("RGB", bg.size, (37, 211, 102))
            bg = Image.blend(bg, verde, g)
        img.paste(bg, (0, LINHA_B[0]))
    return img


def colar(frame, card, mask, sombra_img, topo, alpha, escala, dy):
    if alpha <= 0.01:
        return
    w, h = card.size
    oh = h
    if abs(escala - 1) > 0.002:
        nw, nh = int(w * escala), int(h * escala)
        card = card.resize((nw, nh), Image.BILINEAR)
        mask = mask.resize((nw, nh), Image.BILINEAR)
        sombra_img = sombra_img.resize((int(sombra_img.width * escala), int(sombra_img.height * escala)), Image.BILINEAR)
        w, h = nw, nh
    x = (W - w) // 2
    y = int(topo + dy + (oh - h) / 2)
    pad = (sombra_img.width - w) // 2
    preto = Image.new("RGB", sombra_img.size, (0, 0, 0))
    frame.paste(preto, (x - pad, y - pad + 22), sombra_img.point(lambda v: int(v * alpha)))
    frame.paste(card, (x, y), mask.point(lambda v: int(v * alpha)))


# ---------------------------------------------------------------- faixa de desfoque da legenda
GRAD = np.zeros((LEG_Y1 - LEG_Y0, 1), np.float32)
for i in range(GRAD.shape[0]):
    u = i / (GRAD.shape[0] - 1)
    GRAD[i, 0] = math.sin(math.pi * u) ** 0.8     # esfumado em cima e embaixo, sem borda dura


def desfoque_legenda(frame, forca):
    if forca <= 0.01:
        return frame
    faixa = frame.crop((0, LEG_Y0, W, LEG_Y1))
    peq = faixa.resize((W // 8, (LEG_Y1 - LEG_Y0) // 8), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3))
    borr = peq.resize(faixa.size, Image.BILINEAR)
    borr = Image.blend(borr, Image.new("RGB", borr.size, (0, 0, 0)), 0.22)   # escurece levemente
    m = (GRAD * forca * 255).astype(np.uint8)
    m = Image.fromarray(np.repeat(m, W, axis=1), "L")
    faixa.paste(borr, (0, 0), m)
    frame.paste(faixa, (0, LEG_Y0))
    return frame


# ---------------------------------------------------------------- loop de frames
def main():
    src = f"{BASE}/tmp/junto.mp4"
    dst = f"{BASE}/tmp/junto_fx.mp4"
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", src,
                            "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                            "-pix_fmt", "yuv420p", "-c:a", "copy", "-shortest", dst], stdin=subprocess.PIPE)
    n = 0
    tam = W * H * 3
    while True:
        buf = dec.stdout.read(tam)
        if len(buf) < tam:
            break
        t = n / FPS
        n += 1
        if not (FX_INI <= t <= FX_FIM):
            enc.stdin.write(buf)
            continue
        frame = Image.frombuffer("RGB", (W, H), buf, "raw", "RGB", 0, 1).copy()
        # fundo um pouco mais escuro enquanto as prints estão na tela
        geral = out_cubic((t - T_A) / 0.35) * (1 - out_cubic((t - (T_FIM - 0.35)) / 0.35))
        if geral > 0:
            frame = Image.blend(frame, Image.new("RGB", frame.size, (0, 0, 0)), 0.18 * geral)
        frame = desfoque_legenda(frame, geral)

        # cartão A: entra, rola, sai subindo quando começa o "Com APG"
        ta = t - T_A
        if ta >= 0 and t < T_B + 0.4:
            ent = out_cubic(ta / 0.45)
            sai = out_cubic((t - T_B) / 0.32)
            alpha = ent * (1 - sai)
            escala = (0.90 + 0.10 * out_back(ta / 0.5)) - 0.05 * sai
            dy = (1 - ent) * 90 - sai * 120
            colar(frame, card_a(ta), MASK_A, SOMBRA_A, TOPO_A, alpha, escala, dy)

        # cartão B: entra de baixo, conversa desliza, zoom lento, some no fim
        tb = t - (T_B + 0.08)
        if tb >= 0:
            ent = out_cubic(tb / 0.45)
            sai = out_cubic((t - (T_FIM - 0.35)) / 0.35)
            alpha = ent * (1 - sai)
            escala = 0.90 + 0.10 * out_back(tb / 0.55) + 0.05 * in_out(tb / 4.5)
            dy = (1 - ent) * 110
            colar(frame, card_b(tb), MASK_B, SOMBRA_B, TOPO_B, alpha, escala, dy)

        enc.stdin.write(frame.tobytes())
    enc.stdin.close()
    enc.wait()
    dec.wait()
    print(f"motion: prints de {T_A:.2f}s a {T_FIM:.2f}s (troca em {T_B:.2f}s) → {dst}")


if __name__ == "__main__":
    sys.exit(main())
