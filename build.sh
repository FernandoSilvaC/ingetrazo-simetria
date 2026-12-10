#!/bin/bash
# Gera manifest.txt, extension.json e Simetria_IngeTrazo_v<VER>.zip
set -e
cd "$(dirname "$0")"
VER=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' simetria/__init__.py)
rm -rf simetria/__pycache__
cp LEIA-ME.md LICENSE simetria/
cat > simetria/extension.json <<J
{
  "id": "simetria",
  "name": "Simetria",
  "version": "$VER",
  "summary": "Simetria ao vivo como o modificador Symmetry do 3ds Max: plano arrastável e girável, corte e solda da costura.",
  "ingetrazo": "0.6.5"
}
J
(cd simetria && { echo "# simetria $VER"; find . -type f ! -name manifest.txt ! -name extension.json | sed 's|^\./||' | sort; } > manifest.txt)
rm -f Simetria_IngeTrazo_v*.zip
zip -qrX "Simetria_IngeTrazo_v$VER.zip" simetria
echo "Simetria_IngeTrazo_v$VER.zip"
