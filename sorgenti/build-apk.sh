#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
: "${COCO_ANDROID_PLATFORM:?Set COCO_ANDROID_PLATFORM to the Android platform directory containing android.jar}"
: "${COCO_ANDROID_BUILD_TOOLS:?Set COCO_ANDROID_BUILD_TOOLS to build-tools 35.0.0 directory}"
mkdir -p build/generated build/classes build/dex
"$COCO_ANDROID_BUILD_TOOLS/aapt2" compile --dir app/src/main/res -o build/resources.zip
"$COCO_ANDROID_BUILD_TOOLS/aapt2" link -I "$COCO_ANDROID_PLATFORM/android.jar" --manifest app/src/main/AndroidManifest.xml --min-sdk-version 26 --target-sdk-version 35 --version-code "${COCO_VERSION_CODE:-11}" --version-name "${COCO_VERSION:-1.0.1}" --java build/generated -o build/coco-unsigned.apk build/resources.zip
mapfile -t sources < <(find app/src/main/java build/generated -name '*.java' -print)
if [ -n "${COCO_ECJ_JAR:-}" ]; then
 java -jar "$COCO_ECJ_JAR" -encoding UTF-8 -source 8 -target 8 -classpath "$COCO_ANDROID_PLATFORM/android.jar" -d build/classes "${sources[@]}"
else
 javac -encoding UTF-8 -source 8 -target 8 -classpath "$COCO_ANDROID_PLATFORM/android.jar" -d build/classes "${sources[@]}"
fi
mapfile -t classes < <(find build/classes -name '*.class' -print)
"$COCO_ANDROID_BUILD_TOOLS/d8" --lib "$COCO_ANDROID_PLATFORM/android.jar" --min-api 26 --output build/dex "${classes[@]}"
"${COCO_PYTHON:-python3}" - <<'PY'
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED,ZIP_STORED
import os
# COCO_CONFIG: configurazione privata (es. ~/.coco/config-marta.json) che sostituisce assets/config.json,
# così il codice di Marta non sta mai nel progetto e le compilazioni di lavoro usano il profilo di prova.
cfg=os.environ.get('COCO_CONFIG','')
with ZipFile('build/coco-unsigned.apk','a',ZIP_DEFLATED) as z:
 for p in Path('build/dex').glob('*.dex'):z.write(p,p.name)
 if cfg:z.write(cfg,'assets/config.json')
 for p in Path('app/src/main/assets').rglob('*'):
  if p.is_file():
   if cfg and p.name=='config.json' and p.parent==Path('app/src/main/assets'):continue
   # gli audio restano non compressi: AssetManager.openFd rifiuta gli asset compressi
   ct=ZIP_STORED if p.suffix in('.mp3','.ogg','.wav') else ZIP_DEFLATED
   z.write(p,'assets/'+str(p.relative_to('app/src/main/assets')),compress_type=ct)
PY
"$COCO_ANDROID_BUILD_TOOLS/zipalign" -f 4 build/coco-unsigned.apk build/coco-aligned.apk
# Firma di rilascio stabile se COCO_KEYSTORE e COCO_KEYSTORE_PASS sono impostate; altrimenti firma di sviluppo.
if [ -n "${COCO_KEYSTORE:-}" ] && [ -n "${COCO_KEYSTORE_PASS:-}" ]; then
 "$COCO_ANDROID_BUILD_TOOLS/apksigner" sign --ks "$COCO_KEYSTORE" --ks-pass env:COCO_KEYSTORE_PASS --key-pass env:COCO_KEYSTORE_PASS --out build/Coco-release.apk build/coco-aligned.apk
 "$COCO_ANDROID_BUILD_TOOLS/apksigner" verify --verbose build/Coco-release.apk
else
 if [ ! -f build/debug.keystore ]; then
  keytool -genkeypair -keystore build/debug.keystore -storepass android -keypass android -alias androiddebugkey -dname 'CN=Coco Development,O=Olimpo,C=NL' -keyalg RSA -keysize 2048 -validity 3650 >/dev/null 2>&1
 fi
 "$COCO_ANDROID_BUILD_TOOLS/apksigner" sign --ks build/debug.keystore --ks-pass pass:android --key-pass pass:android --out build/Coco-preview.apk build/coco-aligned.apk
 "$COCO_ANDROID_BUILD_TOOLS/apksigner" verify --verbose build/Coco-preview.apk
fi
