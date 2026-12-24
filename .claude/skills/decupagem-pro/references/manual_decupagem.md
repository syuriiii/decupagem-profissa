# Manual de Decupagem Profissional — vídeo falado

Este manual é o critério editorial. Aplique-o frase a frase ao ler `mapa.md`.

## 1. O que SEMPRE sai
| Tipo | Como reconhecer no mapa | Ação |
|---|---|---|
| Fala fora do roteiro | `[FORA DO ROTEIRO]`, conversa com equipe, "pera", "vou de novo", "tá gravando?", "corta", risada nervosa, comentário sobre o erro ("errei", "ai meu Deus") | remover |
| Falso começo | `[falso começo]`: 1–5 palavras que reaparecem logo em seguida numa frase mais longa ("Hoje a gen… Hoje a gente vai") | remover a tentativa curta |
| Retake inferior | mesmo `grupo_retake` ou mesmo `R#`, várias takes | ficar só com a melhor (seção 2) |
| Repetição interna | `[repetição interna]` com índices ("a gente vai a gente vai") | `pular` a 1ª ocorrência |
| Só hesitação | `[só hesitação]`: "é…", "hum", "então…" soltos | remover |
| Hesitação no início/fim da frase | palavras 0–2 são "então/é/tipo/né/bom" sem função | `de`/`ate` para aparar |
| Silêncio morto | pausa > ~0,45 s sem intenção | o renderizador encurta sozinho |
| Contagem/claquete, tosse, pigarro, respiração alta isolada | trecho curto sem texto útil, prob baixa | remover |

## 2. Como escolher a MELHOR take
Compare todas as candidatas de cada `R#` e escolha nesta ordem de prioridade:
1. **Completa**: cobre a frase inteira do roteiro (cobertura alta) e termina a ideia. Take que para no meio perde, não importa o resto.
2. **Fluida**: sem tropeço, sem palavra trocada/engolida, sem repetição interna. Uma take limpa vence uma take "com mais energia" mas com tropeço.
3. **Fiel**: nota de semelhança alta. Pequenas variações naturais de palavras são OK (fala não precisa ser idêntica ao roteiro); trocas que mudam o sentido não.
4. **Clara**: `prob` média maior = dicção mais limpa/áudio melhor. Desconfie de prob < 0,6.
5. **Ritmo**: entre duas equivalentes, prefira a mais concisa (menos pausas, menos enchimento).
6. **Mais recente**: empate técnico → a última take (o apresentador costuma acertar no fim).

Pode **montar uma frase com pedaços de takes diferentes** (ex.: começo da take 2 + fim da take 3)
só quando nenhuma take está inteira boa, o corte cai numa pausa natural (vírgula/respiração) e
o tom/volume são parecidos. Avise o usuário quando fizer isso.

Se **nenhuma take** de um trecho do roteiro presta: use a menos ruim e marque como
"recomendo regravar" no resumo — nunca invente nem pule em silêncio.

## 3. Ritmo e naturalidade
- O objetivo é soar como alguém que fala bem, não como um robô. Corte seco demais = cansativo.
- Mantenha: respiro curto entre frases (0,12–0,30 s), pausa dramática antes de revelação/punchline, risada genuína ligada ao conteúdo.
- Padrões por estilo (flags do renderizador):
  - Reels/TikTok/Shorts: `--max-pausa 0.30 --respiro 0.12 --zoom 1.10`
  - YouTube padrão: `--max-pausa 0.45 --respiro 0.20 --zoom 1.08` (padrão)
  - Aula/podcast/depoimento: `--max-pausa 0.70 --respiro 0.30 --zoom 1.05`
- Zoom alternado (punch-in) disfarça jump cuts e dá dinamismo. Se houver muitos cortes seguidos
  muito curtos (< 1,5 s), o pisca-pisca de zoom cansa: considere `--zoom 1.05`.

## 4. Ordem e continuidade
- A ordem final segue o **roteiro**, não a ordem de gravação.
- Leia a sequência escolhida em voz alta (mentalmente) pelo texto: cada frase precisa encadear com a próxima ("Então", "E aí", conectivos). Se a take escolhida começa com um conectivo que não faz sentido após a frase anterior, apare com `de`.
- Gancho: os primeiros 3 segundos importam muito. Garanta que a abertura seja a take mais firme e sem hesitação.
- Final: termine na última frase do roteiro/CTA, sem "é isso… tchau… corta".

## 5. Sem roteiro
- Reconstrua o roteiro implícito: a intenção é a sequência de ideias que o apresentador tentou dizer.
- Cada `grupo_retake` = uma ideia; escolha a melhor take (seção 2). Frases sem grupo são únicas: mantenha se fizerem parte do conteúdo.
- Na dúvida se algo é conteúdo ou conversa de bastidor, pergunte ao usuário ou marque como duvidoso.

## 6. Checagem final (obrigatória)
- [ ] Transcrição do vídeo final lida inteira: segue o roteiro, sem duplicatas, sem bastidor.
- [ ] Nenhuma palavra cortada (início/fim de corte) — se aparecer palavra truncada, ajuste `de/ate` ou aumente `--pad-ini/--pad-fim`.
- [ ] Abertura forte, final limpo.
- [ ] Volume uniforme (loudnorm aplicado), sem estalos nos cortes.
- [ ] Resumo para o usuário: duração bruta → final, nº de retakes removidos, trechos duvidosos, trechos para regravar.

## 7. Formato do resumo para o usuário
```
Bruto: 14m32s em 6 arquivos → Final: 1m48s (38 cortes)
Removido: 23 retakes, 9 falsos começos, 4 falas fora do roteiro, ~2m10s de silêncio
| Roteiro | Take escolhida | Por quê |
| R1 "Você sabia que..." | F007 (arq0 2:41) take 3/3 | única completa e sem tropeço |
...
⚠️ R6 sem take limpa — recomendo regravar "..."
```
