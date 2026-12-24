#!/usr/bin/env python3
"""Monta o MAPA DE DECUPAGEM a partir das transcrições (e do roteiro, se houver).

- Quebra a fala em FRASES (F001, F002...) usando pausas e pontuação.
- Liga cada frase à frase do roteiro mais parecida (R1, R2...), com nota 0-100 e cobertura.
- Agrupa RETAKES (mesma ideia dita de novo), marca FALSOS COMEÇOS e REPETIÇÕES INTERNAS.
- Marca o que é FORA DO ROTEIRO (conversa, "pera", testes...).

Uso:
  python3 preparar_decupagem.py trabalho/*.json [--roteiro roteiro.txt] --saida trabalho/

Gera: trabalho/frases.json (máquina) e trabalho/mapa.md (para o Claude ler e decidir).
"""
import argparse
import json
import os
import re
import sys
import unicodedata

from rapidfuzz import fuzz

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from audio_util import Audio  # noqa: E402

PAUSA_QUEBRA = 0.30      # pausa (s) que encerra uma frase
SILENCIO_REAL = 0.28     # silêncio no áudio que força quebra mesmo se o Whisper 'esticar' a palavra
PAUSA_QUEBRA_PONTO = 0.12
HESITACOES = {"ah", "ãh", "aham", "eh", "é", "hum", "hm", "humm", "uh", "um", "tipo", "né", "então", "pera", "peraí"}


def norm(txt):
    txt = unicodedata.normalize("NFKD", txt.lower())
    txt = "".join(c for c in txt if not unicodedata.combining(c))
    txt = re.sub(r"[^a-z0-9 ]+", " ", txt)
    return re.sub(r"\s+", " ", txt).strip()


def quebrar_roteiro(texto):
    texto = texto.replace("\r", "")
    partes = []
    for bloco in re.split(r"\n\s*\n|\n", texto):
        bloco = bloco.strip()
        if not bloco:
            continue
        for s in re.split(r"(?<=[.!?…])\s+", bloco):
            s = s.strip()
            if len(norm(s)) >= 2:
                partes.append(s)
    return [{"id": f"R{i + 1}", "texto": s, "norm": norm(s)} for i, s in enumerate(partes)]


def ajustar_por_audio(ws, au):
    """Whisper às vezes estica palavras sobre silêncios. Usa a energia do áudio para
    corrigir início/fim das palavras e marcar onde há silêncio real entre elas."""
    sil = au.silencios(0, au.dur, SILENCIO_REAL)
    j = 0
    for k in range(len(ws) - 1):
        a, b = ws[k], ws[k + 1]
        while j < len(sil) and sil[j][1] < a["ini"]:
            j += 1
        for s0, s1 in sil[j:]:
            if s0 > b["fim"]:
                break
            # silêncio real entre o começo da palavra k e o fim da k+1
            if s0 >= a["ini"] + 0.05 and s1 <= b["fim"] - 0.05:
                a["fim"] = round(min(a["fim"], s0 + 0.02), 3)
                b["ini"] = round(max(b["ini"], s1 - 0.02), 3)
                a["quebra"] = True
                break
    return ws


def frases_de(transc, idx_arq, inicio_id):
    ws = ajustar_por_audio(transc["palavras"], Audio.get(transc["audio"]))
    frases, atual = [], []

    def fecha():
        if atual:
            frases.append(atual.copy())
            atual.clear()

    for i, w in enumerate(ws):
        if atual:
            gap = w["ini"] - atual[-1]["fim"]
            termina_ponto = atual[-1]["w"][-1:] in ".?!…"
            if gap > PAUSA_QUEBRA or atual[-1].get("quebra") or (termina_ponto and gap > PAUSA_QUEBRA_PONTO):
                fecha()
        atual.append(w)
    fecha()

    out = []
    for k, f in enumerate(frases):
        fid = f"F{inicio_id + k:03d}"
        out.append({
            "id": fid,
            "arq": idx_arq,
            "arquivo": transc["arquivo"],
            "audio": transc["audio"],
            "ini": f[0]["ini"],
            "fim": f[-1]["fim"],
            "texto": " ".join(w["w"] for w in f),
            "norm": norm(" ".join(w["w"] for w in f)),
            "palavras": f,
            "prob_media": round(sum(w["prob"] for w in f) / len(f), 3),
        })
    return out


def repeticao_interna(tokens):
    """Acha 'a gente vai a gente vai' -> (início, fim) da 1ª ocorrência, a ser cortada."""
    achados = []
    for n in range(8, 0, -1):
        for i in range(len(tokens) - 2 * n + 1):
            if tokens[i:i + n] == tokens[i + n:i + 2 * n] and not (n == 1 and len(tokens[i]) <= 2):
                if not any(a <= i < b for a, b in achados):
                    achados.append((i, i + n))
    return sorted(achados)


def cobertura(frase_norm, sent_norm):
    st = sent_norm.split()
    ft = set(frase_norm.split())
    if not st:
        return 0.0
    hit = sum(1 for t in st if t in ft or any(fuzz.ratio(t, x) >= 85 for x in ft))
    return hit / len(st)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("transcricoes", nargs="+")
    ap.add_argument("--roteiro")
    ap.add_argument("--saida", default="trabalho")
    a = ap.parse_args()

    transcs = [json.load(open(p)) for p in sorted(a.transcricoes) if os.path.basename(p) != "frases.json"]
    frases = []
    for i, t in enumerate(transcs):
        frases += frases_de(t, i, len(frases) + 1)

    roteiro = quebrar_roteiro(open(a.roteiro).read()) if a.roteiro else []

    # --- ligação com roteiro ---
    for f in frases:
        f["flags"] = []
        if roteiro and f["norm"]:
            def nota(fn, tx):
                if len(fn) < len(tx):
                    sc = fuzz.partial_ratio(fn, tx) if len(fn) >= 10 else fuzz.ratio(fn, tx)
                else:
                    sc = fuzz.token_set_ratio(fn, tx)
                # penaliza frase gravada bem maior que o trecho do roteiro (bate só em parte)
                return sc * (0.6 + 0.4 * min(1, len(tx) / max(1, len(fn))))
            simples = [(nota(f["norm"], r["norm"]), j) for j, r in enumerate(roteiro)]
            s1, j1 = max(simples)
            ids, tx, sc = [roteiro[j1]["id"]], roteiro[j1]["norm"], s1
            # par de frases do roteiro só se a fala é claramente mais longa que uma frase só
            if len(f["norm"]) > 1.25 * len(roteiro[j1]["norm"]):
                for j in (j1 - 1, j1):
                    if 0 <= j < len(roteiro) - 1:
                        txp = roteiro[j]["norm"] + " " + roteiro[j + 1]["norm"]
                        sp = nota(f["norm"], txp)
                        if sp > sc + 5:
                            ids, tx, sc = [roteiro[j]["id"], roteiro[j + 1]["id"]], txp, sp
            f["roteiro"] = ids
            f["nota"] = round(sc)
            f["cobertura"] = round(cobertura(f["norm"], tx), 2)
            if sc < 60:
                f["flags"].append("FORA DO ROTEIRO")
            elif sc < 75:
                f["flags"].append("duvidoso")
        toks = f["norm"].split()
        if toks and all(t in HESITACOES for t in toks):
            f["flags"].append("só hesitação")
        rep = repeticao_interna([norm(w["w"]) for w in f["palavras"]])  # índices = índices de palavra
        if rep:
            f["repeticoes_internas"] = rep
            f["flags"].append("repetição interna")
        if f["prob_media"] < 0.6:
            f["flags"].append("áudio/transcrição incerta")

    # --- grupos de retake (independe do roteiro) ---
    pai = list(range(len(frases)))

    def raiz(x):
        while pai[x] != x:
            pai[x] = pai[pai[x]]
            x = pai[x]
        return x

    for i, fi in enumerate(frases):
        ti = fi["norm"].split()
        if not ti:
            continue
        for j in range(i + 1, min(i + 8, len(frases))):
            fj = frases[j]
            tj = fj["norm"].split()
            if not tj or fj["arq"] != fi["arq"] and j > i + 2:
                continue
            k = min(4, len(ti), len(tj))
            inicio_igual = k >= 2 and fuzz.ratio(" ".join(ti[:k]), " ".join(tj[:k])) >= 80
            parecido = fuzz.token_set_ratio(fi["norm"], fj["norm"]) >= 75 and min(len(ti), len(tj)) >= 3
            mesmo_r = roteiro and fi.get("roteiro") and fi.get("roteiro") == fj.get("roteiro") \
                and not {"FORA DO ROTEIRO", "duvidoso"} & set(fi["flags"] + fj["flags"])
            if inicio_igual or parecido or mesmo_r:
                pai[raiz(j)] = raiz(i)
                if len(ti) <= 5 and len(tj) > len(ti) and inicio_igual and "falso começo" not in fi["flags"]:
                    fi["flags"].append("falso começo")
    grupos = {}
    for i, f in enumerate(frases):
        grupos.setdefault(raiz(i), []).append(f["id"])
    g_id = 0
    for membros in grupos.values():
        if len(membros) > 1:
            g_id += 1
            for f in frases:
                if f["id"] in membros:
                    f["grupo_retake"] = f"G{g_id}"
                    f["take"] = f"{membros.index(f['id']) + 1}/{len(membros)}"

    # --- saída ---
    os.makedirs(a.saida, exist_ok=True)
    json.dump({"arquivos": [t["arquivo"] for t in transcs], "roteiro": roteiro, "frases": frases},
              open(os.path.join(a.saida, "frases.json"), "w"), ensure_ascii=False, indent=1)

    L = []
    dur_total = sum(t["duracao"] for t in transcs)
    L.append("# MAPA DE DECUPAGEM\n")
    L.append(f"Arquivos: {len(transcs)} | Material bruto: {dur_total / 60:.1f} min | Frases: {len(frases)}\n")
    for i, t in enumerate(transcs):
        L.append(f"- arq{i}: `{os.path.basename(t['arquivo'])}` ({t['duracao']:.0f}s)")
    if roteiro:
        L.append("\n## Roteiro → candidatos (melhor take a escolher)\n")
        for r in roteiro:
            cands = [f for f in frases if f.get("roteiro") and r["id"] in f["roteiro"]
                     and "FORA DO ROTEIRO" not in f["flags"]]
            L.append(f"### {r['id']}: {r['texto']}")
            if not cands:
                L.append("  ⚠️ NENHUMA TAKE ENCONTRADA (falta gravar ou trecho improvisado diferente)")
            for f in cands:
                L.append(f"  - {f['id']} arq{f['arq']} {f['ini']:.2f}–{f['fim']:.2f} ({f['fim'] - f['ini']:.1f}s) "
                         f"nota {f['nota']} cob {int(f['cobertura'] * 100)}% prob {f['prob_media']} "
                         f"{f.get('take', '')} {' '.join('['+x+']' for x in f['flags'])}")
            L.append("")
    L.append("\n## Transcrição completa por frase (ordem de gravação)\n")
    L.append("Formato: ID arq início–fim | roteiro/nota | grupo/take | flags | texto")
    L.append("Frases com flag mostram as palavras numeradas (idx:palavra@tempo) para corte fino.\n")
    for f in frases:
        meta = []
        if f.get("roteiro"):
            meta.append(f"{'+'.join(f['roteiro'])}/{f['nota']}")
        if f.get("grupo_retake"):
            meta.append(f"{f['grupo_retake']} take {f['take']}")
        L.append(f"**{f['id']}** arq{f['arq']} {f['ini']:.2f}–{f['fim']:.2f} | {' | '.join(meta)} "
                 f"{' '.join('['+x+']' for x in f['flags'])}\n  {f['texto']}")
        if f["flags"] or f.get("grupo_retake"):
            L.append("  palavras: " + " ".join(f"{k}:{w['w']}@{w['ini']:.2f}" for k, w in enumerate(f["palavras"])))
        if f.get("repeticoes_internas"):
            L.append(f"  repetições internas (idx a cortar): {f['repeticoes_internas']}")
    open(os.path.join(a.saida, "mapa.md"), "w").write("\n".join(L) + "\n")
    print(f"OK: {len(frases)} frases, {g_id} grupos de retake → {a.saida}/mapa.md e frases.json")


if __name__ == "__main__":
    main()
