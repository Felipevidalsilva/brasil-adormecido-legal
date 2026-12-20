#!/usr/bin/env python3
"""Libera uma semana de histórias: move conteudo/rascunhos/semana-NN/*.md para conteudo/historias/.

Uso: python3 gerador/aprovar_semana.py 2
Cada história só aparece no site na data/hora do campo "publicar" (o robô roda sozinho todo dia).
Pelo navegador: no GitHub, aba Actions > "Blog: publicar" > Run workflow > campo "aprovar_semana" = 2.
"""
import shutil
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
n = int(sys.argv[1])
pasta = RAIZ / "conteudo" / "rascunhos" / f"semana-{n:02d}"
arquivos = sorted(pasta.glob("*.md"))
if not arquivos:
    raise SystemExit(f"Nada em {pasta}")
for a in arquivos:
    shutil.move(str(a), RAIZ / "conteudo" / "historias" / a.name)
    print("aprovada:", a.name)
pasta.rmdir()
