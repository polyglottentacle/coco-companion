#!/usr/bin/env bash
# Compila Coco su questo PC Windows (da Git Bash), con la firma stabile.
#   bash compila.sh 1.5.0 18            → APK di PROVA (profilo «Prove», codice in app/src/main/assets/config.json)
#   bash compila.sh 1.5.0 18 marta   → APK per MARTA (codice letto da ~/.coco/config-marta.json, mai copiato nel progetto)
# Risultato: build/Coco-release.apk. La firma resta la stessa (~/.coco/coco-release.keystore): gli aggiornamenti si installano sopra.
set -euo pipefail
cd "$(dirname "$0")"
[ $# -ge 2 ] || { echo "Uso: bash compila.sh <versione> <codice> [marta]"; exit 1; }
export COCO_ANDROID_PLATFORM="$HOME/AppData/Local/Android/Sdk/platforms/android-36"
export COCO_ANDROID_BUILD_TOOLS="$PWD/strumenti/build-tools-windows"   # involucri per aapt2/d8/zipalign/apksigner di Windows
export COCO_PYTHON="$HOME/AppData/Local/Programs/Python/Python311/python"  # non «python3»: l'alias dello Store lo intercetta
export COCO_VERSION="$1" COCO_VERSION_CODE="$2"
export COCO_KEYSTORE="$HOME/.coco/coco-release.keystore"
COCO_KEYSTORE_PASS="$(cat "$HOME/.coco/keystore-pass.txt")"; export COCO_KEYSTORE_PASS
unset COCO_CONFIG
if [ "${3:-}" = "marta" ]; then
 [ -f "$HOME/.coco/config-marta.json" ] || { echo "Manca ~/.coco/config-marta.json"; exit 1; }
 COCO_CONFIG="$(cygpath -m "$HOME/.coco/config-marta.json")"; export COCO_CONFIG
fi
rm -rf build/classes build/dex build/generated build/*.apk
bash build-apk.sh
echo "Pronto: $(pwd)/build/Coco-release.apk (versione $1, codice $2, profilo ${3:-prove})"
