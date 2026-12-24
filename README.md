# decupagem-profissa

Decupagem e edição profissional de vídeos falados com o Claude: tira erros de gravação,
retakes, falsos começos, falas fora do roteiro e mini-silêncios, mantém a melhor take de cada
frase e monta um vídeo dinâmico, com legenda.

## Estrutura

```
.claude/skills/decupagem-pro/   skill (carregada automaticamente em sessões do Claude Code neste repo)
  SKILL.md                      fluxo de trabalho
  references/manual_decupagem.md  critérios editoriais (melhor take, ritmo, checagem)
  scripts/                      baixar_drive, transcrever, preparar_decupagem, renderizar, audio_util
  fonts/                        Creato Display (SIL OFL 1.1)
projetos/apg-vlog/              narração + B-roll (anúncio APG): montar.py, motion.py
exemplos/teste-sintetico/       mapa de decupagem do teste com voz sintética
```

## Uso rápido (Claude Code)

Abra uma sessão neste repositório e peça, por exemplo:
> "Decupa estes vídeos: <link do Drive> — roteiro: <texto> — vertical, com legenda."

Instalar dependências: `bash .claude/skills/decupagem-pro/scripts/setup.sh`

## Projeto apg-vlog

`python3 projetos/apg-vlog/montar.py` remonta o vídeo. Precisa, dentro de `projetos/apg-vlog/`:
- `brutos/Video/` (vídeos IMG_11xx do Drive) e `trabalho/audio0N.json|.wav`
  (gerados por `transcrever.py` a partir dos áudios em ordem);
- `assets/print_grupos.jpg` e `assets/print_mentoria.jpg` para a animação (`motion.py`).

Mídia bruta, prints e vídeos renderizados não são versionados (veja `.gitignore`).
