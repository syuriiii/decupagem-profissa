#!/usr/bin/env python3
"""Montagem narração (voice-over) + B-roll, com legenda Creato Display Bold."""
import json
import os
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.abspath(os.path.join(BASE, "..", "..", ".claude", "skills", "decupagem-pro"))
sys.path.insert(0, os.path.join(SKILL, "scripts"))
from audio_util import Audio  # noqa: E402

V = BASE + "/brutos/Video/"
W, H, FPS = 1080, 1920, 30
PAUSA_MEIO = 0.30   # respiro entre "Sem APG" e "Com APG"
PAUSA_CENA = 0.45   # respiro entre cenas (áudios)
# palavras que nunca devem terminar uma legenda
FRACAS = {"o", "a", "os", "as", "e", "de", "do", "da", "dos", "das", "em", "no", "na", "nos", "nas", "um",
          "uma", "que", "eu", "meu", "meus", "minha", "pro", "pra", "para", "com", "se", "por", "mais", "me", "é"}

# (áudio, metade 0=sem/1=com, vídeo, início no vídeo, centro_y do crop)
PLANO = [
    (1, 0, "IMG_1101.MOV", 7.0, 0.5),
    (1, 1, "IMG_1103.MOV", 1.6, 0.5),
    (2, 0, "IMG_1105.MOV", 9.0, 0.5),
    (2, 1, "IMG_1104.MOV", 4.0, 0.5),
    (3, 0, "IMG_1112.MOV", 0.3, 0.5),
    (3, 1, "IMG_1113.MOV", 8.5, 0.5),
    (4, 0, "IMG_1115.MOV", 0.3, 0.5),
    (4, 1, "IMG_1118.MP4", 1.0, 0.45),
    (5, 0, "IMG_1101.MOV", 29.3, 0.5),
    (5, 1, "IMG_1103.MOV", 6.5, 0.5),
]


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(" ".join(cmd) + "\n" + r.stderr[-2000:])


def metades(n):
    t = json.load(open(f"{BASE}/trabalho/audio0{n}.json"))
    t["audio"] = os.path.join(BASE, "trabalho", os.path.basename(t["audio"]))  # independe de onde o projeto está
    ws = t["palavras"]
    # divide no maior silêncio entre palavras (fronteira Sem APG / Com APG)
    com = [i for i in range(1, len(ws) - 1) if ws[i]["w"].lower().strip(",.") == "com"
           and ws[i + 1]["w"].upper().startswith("APG")]
    k = com[0] - 1 if com else max(range(len(ws) - 1), key=lambda i: ws[i + 1]["ini"] - ws[i]["fim"])
    return t, [ws[:k + 1], ws[k + 1:]]


def main():
    out = BASE + "/final"
    tmp = BASE + "/tmp"
    os.makedirs(out, exist_ok=True)
    os.makedirs(tmp, exist_ok=True)
    segs = []  # (wav, a_ini, a_fim, palavras, video, v_ini, cy)
    for idx, (n, h, vid, v0, cy) in enumerate(PLANO):
        t, ms = metades(n)
        au = Audio.get(t["audio"])
        ws = ms[h]
        s = au.inicio_fala(au.snap(ws[0]["ini"], 0.25, 0.05), ws[0]["fim"]) - 0.06
        e = au.fim_fala(au.snap(ws[-1]["fim"], 0.05, 0.4, "depois"), ws[-1]["ini"]) + 0.10
        ultimo = idx == len(PLANO) - 1
        pausa = 0.6 if ultimo else (PAUSA_MEIO if h == 0 else PAUSA_CENA)
        if h == 0:  # pausa real do áudio, sem invadir a próxima fala
            prox = au.inicio_fala(ms[1][0]["ini"] - 0.3, ms[1][0]["fim"]) - 0.06
            e2 = min(e + pausa, prox)
        else:
            e2 = min(e + pausa, au.dur)
        segs.append(dict(wav=t["audio"], a0=max(0, s), a1=e2, fala_fim=e, ws=ws, vid=vid, v0=v0, cy=cy))

    # ---- áudio e vídeo por segmento
    partes = []
    for i, g in enumerate(segs):
        d = g["a1"] - g["a0"]
        p = f"{tmp}/s{i:02d}.mp4"
        ar = W / H
        vf = (f"crop='min(iw,ih*{ar})':'min(ih,iw/{ar})':'(iw-min(iw,ih*{ar}))/2':"
              f"'(ih-min(ih,iw/{ar}))*{g['cy']}',scale={W}:{H}:flags=lanczos,fps={FPS},setsar=1,format=yuv420p")
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{g['v0']:.3f}", "-i", V + g["vid"],
             "-ss", f"{g['a0']:.3f}", "-i", g["wav"], "-t", f"{d:.3f}",
             "-map", "0:v:0", "-map", "1:a:0", "-vf", vf,
             "-af", f"aresample=48000,aformat=channel_layouts=stereo,afade=t=in:d=0.02,afade=t=out:st={d - 0.03:.3f}:d=0.03",
             "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-c:a", "aac", "-b:a", "192k",
             "-video_track_timescale", "90000", p])
        partes.append(p)
        print(f"{i + 1:2d}. {g['vid']} @{g['v0']:.1f}s  ({d:.2f}s)  {' '.join(w['w'] for w in g['ws'])}")
    lst = f"{tmp}/lista.txt"
    open(lst, "w").write("".join(f"file '{p}'\n" for p in partes))
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", f"{tmp}/junto.mp4"])

    # ---- legendas (orgânicas: sem destaque, frases curtas)
    eventos, off = [], 0.0
    for g in segs:
        ws = [(w["ini"] - g["a0"] + off, w["fim"] - g["a0"] + off, w["w"]) for w in g["ws"]]
        grupo = []
        for j, w in enumerate(ws):
            grupo.append(w)
            txt = " ".join(x[2] for x in grupo)
            fim_frase = w[2][-1:] in ".?!"
            virgula = w[2][-1:] == ","
            fraca = w[2].lower().strip(",.") in FRACAS
            limite = len(txt) >= 22 and (not fraca or len(txt) >= 34)
            if j == len(ws) - 1 or fim_frase or limite or (virgula and len(txt) >= 10):
                eventos.append([grupo[0][0], grupo[-1][1], txt])
                grupo = []
        g["t0"] = off
        g["palavras_globais"] = [{"w": w[2], "ini": round(w[0], 3), "fim": round(w[1], 3)} for w in ws]
        off += g["a1"] - g["a0"]
    json.dump({"duracao": off, "segmentos": [{"t0": g["t0"], "vid": g["vid"], "palavras": g["palavras_globais"]}
                                             for g in segs]}, open(f"{tmp}/timeline.json", "w"), ensure_ascii=False)
    for k, ev in enumerate(eventos):  # cada legenda fica até a próxima (sem piscar), máx +0.5s
        nxt = eventos[k + 1][0] if k + 1 < len(eventos) else ev[1] + 0.5
        ev[1] = nxt if nxt - ev[1] < 0.5 else ev[1] + 0.25

    def ts(t):
        h_, r = divmod(max(0, t), 3600)
        m, s = divmod(r, 60)
        return f"{int(h_)}:{int(m):02d}:{s:05.2f}"

    def limpa(x):
        x = x.strip()
        return x.rstrip(".,;") if not x.endswith("?") else x

    ass = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Leg,Creato Display,64,&H00FFFFFF,&H00FFFFFF,&H00000000,&H73000000,-1,0,0,0,100,100,0,0,1,0,3,2,80,80,560,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ass += "\n".join(f"Dialogue: 0,{ts(a)},{ts(b)},Leg,,0,0,0,,{{\\blur0.6}}{limpa(t)}" for a, b, t in eventos) + "\n"
    open(f"{out}/legenda.ass", "w").write(ass)
    srt = []
    for k, (a, b, t) in enumerate(eventos, 1):
        f = lambda x: f"{int(x // 3600):02d}:{int(x // 60 % 60):02d}:{int(x % 60):02d},{int(round(x % 1 * 1000)) % 1000:03d}"  # noqa: E731
        srt.append(f"{k}\n{f(a)} --> {f(b)}\n{limpa(t)}\n")
    open(f"{out}/legenda.srt", "w").write("\n".join(srt))

    base = f"{tmp}/junto.mp4"
    if os.path.exists(f"{BASE}/motion.py"):  # animação das prints + desfoque sob a legenda
        run(["python3", f"{BASE}/motion.py"])
        base = f"{tmp}/junto_fx.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-i", base,
         "-vf", f"ass={out}/legenda.ass:fontsdir={SKILL}/fonts",
         "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", f"{out}/APG_final.mp4"])
    run(["ffmpeg", "-y", "-v", "error", "-i", base, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", f"{out}/APG_sem_legenda.mp4"])
    print(f"\nPRONTO: {out}/APG_final.mp4  ({off:.1f}s)")


if __name__ == "__main__":
    main()
