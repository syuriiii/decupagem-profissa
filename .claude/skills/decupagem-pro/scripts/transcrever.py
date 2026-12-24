#!/usr/bin/env python3
"""Transcreve vídeos com timestamps POR PALAVRA (faster-whisper), mantendo erros,
falsos começos e repetições (essencial para decupagem).

Uso:
  python3 transcrever.py brutos/*.mp4 --saida trabalho/ [--modelo large-v3-turbo] [--idioma pt]

Gera, para cada vídeo:  trabalho/<nome>.json  (palavras + segmentos)
"""
import argparse
import json
import os
import subprocess
import sys
import time
import wave

import numpy as np

from faster_whisper import WhisperModel

# Prompt em estilo "fala crua": incentiva o Whisper a NÃO limpar hesitações e repetições.
PROMPT_FALA_CRUA = (
    "Ãh, então, é... tipo, tá, deixa eu, deixa eu falar de novo. Hum, pera. "
    "Então hoje, então hoje a gente vai, a gente vai ver isso."
)


def extrair_audio(video, wav):
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", video, "-vn", "-ac", "1", "-ar", "16000", wav],
        check=True,
    )


def duracao(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return float(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("videos", nargs="+")
    ap.add_argument("--saida", default="trabalho")
    ap.add_argument("--modelo", default="large-v3-turbo",
                    help="large-v3-turbo (melhor custo-benefício), small (rápido), large-v3 (máxima precisão)")
    ap.add_argument("--idioma", default="pt")
    ap.add_argument("--threads", type=int, default=os.cpu_count() or 4)
    a = ap.parse_args()

    os.makedirs(a.saida, exist_ok=True)
    print(f"Carregando modelo {a.modelo}...", flush=True)
    try:
        import ctranslate2
        tem_gpu = ctranslate2.get_cuda_device_count() > 0
    except Exception:  # noqa: BLE001
        tem_gpu = False
    model = WhisperModel(a.modelo, device="cuda" if tem_gpu else "cpu",
                         compute_type="float16" if tem_gpu else "int8", cpu_threads=a.threads)

    for video in a.videos:
        nome = os.path.splitext(os.path.basename(video))[0]
        destino = os.path.join(a.saida, nome + ".json")
        if os.path.exists(destino):
            print(f"[pula] {destino} já existe")
            continue
        wav = os.path.join(a.saida, nome + ".wav")
        extrair_audio(video, wav)
        dur = duracao(wav)
        t0 = time.time()
        print(f"Transcrevendo {video} ({dur:.0f}s)...", flush=True)
        with wave.open(wav) as wf:  # lê o WAV direto (evita incompatibilidades do PyAV)
            audio = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768
        segs, info = model.transcribe(
            audio,
            language=a.idioma,
            word_timestamps=True,
            vad_filter=False,                 # não descartar falas curtas/falsos começos
            condition_on_previous_text=False, # evita "limpar" repetições e alucinar
            initial_prompt=PROMPT_FALA_CRUA,
            beam_size=5,
            temperature=[0.0, 0.2, 0.4],
        )
        segmentos, palavras = [], []
        for s in segs:
            ws = []
            for w in (s.words or []):
                item = {"w": w.word.strip(), "ini": round(w.start, 3), "fim": round(w.end, 3),
                        "prob": round(w.probability, 3)}
                if item["w"]:
                    ws.append(item)
                    palavras.append(item)
            segmentos.append({"ini": round(s.start, 3), "fim": round(s.end, 3), "texto": s.text.strip()})
            print(f"  [{s.start:7.2f} → {s.end:7.2f}] {s.text.strip()}", flush=True)
        json.dump({
            "arquivo": os.path.abspath(video),
            "audio": os.path.abspath(wav),
            "duracao": dur,
            "idioma": info.language,
            "segmentos": segmentos,
            "palavras": palavras,
        }, open(destino, "w"), ensure_ascii=False, indent=1)
        print(f"  ok em {time.time() - t0:.0f}s → {destino}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
