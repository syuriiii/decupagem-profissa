"""Análise de áudio compartilhada (energia em janelas de 10 ms)."""
import wave

import numpy as np

FRAME = 0.01  # 10 ms


class Audio:
    cache = {}

    def __init__(self, path):
        with wave.open(path) as w:
            sr = w.getframerate()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
        hop = int(sr * FRAME)
        n = len(x) // hop
        rms = np.sqrt(np.mean(x[: n * hop].reshape(n, hop) ** 2, axis=1) + 1e-10)
        self.db = 20 * np.log10(rms)
        fala = self.db[self.db > np.percentile(self.db, 10) + 10]
        self.piso = float(np.percentile(self.db, 10))
        self.nivel_fala = float(np.median(fala)) if len(fala) else self.piso + 30
        # limiar de "silêncio": entre o ruído de fundo e a fala
        # silêncio = bem abaixo da voz (30 dB) ou pouco acima do ruído de fundo; nunca perto da voz
        self.lim = min(max(self.piso + 10, self.nivel_fala - 30), self.nivel_fala - 12)
        self.dur = n * FRAME

    @classmethod
    def get(cls, path):
        if path not in cls.cache:
            cls.cache[path] = Audio(path)
        return cls.cache[path]

    def quieto(self, t):
        i = int(t / FRAME)
        return 0 <= i < len(self.db) and self.db[i] < self.lim

    def snap(self, t, antes, depois, preferir="antes"):
        """Ponto silencioso mais próximo de t na janela [t-antes, t+depois]."""
        a, b = max(0, int((t - antes) / FRAME)), min(len(self.db) - 1, int((t + depois) / FRAME))
        if b <= a:
            return t
        idx = np.arange(a, b + 1)
        q = idx[self.db[a:b + 1] < self.lim]
        if len(q):
            alvo = int(t / FRAME)
            d = np.abs(q - alvo) + (np.where(q > alvo, 0.5, 0) if preferir == "antes" else np.where(q < alvo, 0.5, 0))
            return float(q[np.argmin(d)] * FRAME)
        return float(idx[np.argmin(self.db[a:b + 1])] * FRAME)

    def silencios(self, ini, fim, minimo):
        """Trechos silenciosos [s,e] com duração >= minimo dentro de [ini,fim]."""
        a, b = int(ini / FRAME), min(len(self.db), int(fim / FRAME))
        out, run = [], None
        for i in range(a, b):
            if self.db[i] < self.lim:
                run = i if run is None else run
            else:
                if run is not None and (i - run) * FRAME >= minimo:
                    out.append((run * FRAME, i * FRAME))
                run = None
        return out

    def inicio_fala(self, t, limite):
        """A partir de t, avança enquanto for silêncio (até 'limite') → início real da fala."""
        i, fim = int(t / FRAME), min(len(self.db) - 1, int(limite / FRAME))
        while i < fim and self.db[i] < self.lim:
            i += 1
        return i * FRAME

    def fim_fala(self, t, limite):
        """A partir de t, recua enquanto for silêncio (até 'limite') → fim real da fala."""
        i, ini = min(len(self.db) - 1, int(t / FRAME)), max(0, int(limite / FRAME))
        while i > ini and self.db[i] < self.lim:
            i -= 1
        return (i + 1) * FRAME
