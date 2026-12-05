<p align="center">
  <img src="sorgenti/app/src/main/assets/coco.png" width="200" alt="Coco, a black-and-white cat waving">
</p>

<h1 align="center">Coco</h1>

<p align="center">
  <b>A self-hosted AI companion cat for Android.</b><br>
  Built for one real, non-technical person, and engineered as if it had to work every single day.
</p>

<p align="center">
  <code>Android · Java 8, no Gradle</code>&nbsp;
  <code>Python 3 · SQLite</code>&nbsp;
  <code>Claude API</code>&nbsp;
  <code>Cloudflare quick tunnel</code>&nbsp;
  <code>local voice cloning</code>&nbsp;
  <code>Electron</code>
</p>

---

## Overview

Coco is an animated cat that lives on an Android phone. You talk or write to it in Spanish. It answers briefly and warmly, remembers only what you ask it to remember, and leaves you a few words every morning. It can also float above other apps as a small overlay.

The intelligence is not in the app. It lives in **the den** (*la cuccia*), a small Python server on a Windows laptop at home that keeps the memory, enforces a monthly budget and talks to Claude. The phone never holds an API key.

Three constraints shaped every decision:

1. **The user is not technical at all.** Installing the APK and opening it has to be enough: no settings, no accounts, no addresses.
2. **Money is tight.** Every message goes to a frontier model, so spending must be bounded and no message may ever be paid twice.
3. **Privacy is a promise.** Whoever runs the server sees costs and failures, never conversations.

**Status:** v1.5.0, delivered to its user in December 2026.

## Highlights

| | |
|---|---|
| **Zero-setup connection** | The server's public address changes on every restart; the app finds it on its own through a *doorbell*, a one-file JSON on GitHub. |
| **Self-healing home server** | A scheduled guardian checks reachability *through the tunnel* every 5 minutes and rebuilds it when needed. Logged recoveries take **31–81 s**, including right after the laptop wakes from sleep. |
| **Pay once, never twice** | Every chat request carries an ID. A request the den has already answered returns the stored reply instead of calling the model again. |
| **Server-side budgets** | A monthly cap per profile, reserved inside a `BEGIN IMMEDIATE` transaction before each model call and settled with the real cost afterwards. Over the cap, the API answers `429`. |
| **Privacy by construction** | No request logging at all. Pairing codes are 256-bit random tokens stored only as SHA-256 hashes. Memories reach the model only when the user saves them on purpose. |
| **A voice of its own** | Replies can be read aloud by a voice cloned locally on the same laptop. An optional cloud voice ships disabled. When on, it deletes every clip from the provider's history, and if a deletion fails it suspends itself. |
| **Tiny, reproducible build** | `aapt2 → javac → d8 → zipalign → apksigner` in a 45-line shell script, with a stable signing key kept outside the repository. |

## Architecture

```mermaid
flowchart LR
    subgraph phone["Android phone"]
        app["Coco app<br/>Java · overlay · notifications"]
    end
    subgraph gh["GitHub"]
        bell["doorbell repo<br/>dove.json = current address"]
    end
    subgraph home["Windows laptop at home"]
        tunnel["cloudflared<br/>quick tunnel"]
        den["den · server.py<br/>SQLite · budget · memory"]
        voice["voice service<br/>local clone · :8788"]
        guard["guardian<br/>every 5 min"]
    end
    claude["Claude API"]

    app -- "1 · where is home?" --> bell
    app -- "2 · HTTPS + pairing code" --> tunnel --> den
    den --> claude
    den --> voice
    guard -. "rebuilds the tunnel<br/>and republishes the address" .-> tunnel
    guard -.-> bell
```

| Component | Path | Role |
|---|---|---|
| Android app | `sorgenti/app` | UI and animated pet, overlay mini-menu (*Escribe / Habla*), daily phrase and reminders, importable episodes, digital-assistant entry point. |
| Den | `sorgenti/server/server.py` | Standard-library HTTP server on `127.0.0.1:8787` backed by SQLite. It handles chat, the daily phrase, the voice queue, memories, data deletion and an owner-only status endpoint. |
| Voice | `voce-locale/` | Local voice-clone service (Chatterbox) on `:8788`, plus the optional cloud voice. The cloud voice has its own small CLI (`stato`, `clona`, `prova`, `accendi`, `spegni`). |
| Doorbell | separate public repository | One JSON file with the current tunnel address, written with `gh api` by the start-up script. |
| Windows operations | `avvia-coco-tutto.ps1` · `guardiano-tunnel.py` · `installa-guardiano.ps1` · `stato-coco.ps1` | Start everything when the laptop starts, guard the tunnel, and run a 9-point health check. |
| Desktop prototype | `sorgenti/desktop` | Electron: the same cat as a transparent, always-on-top desktop pet. |

## Engineering notes

### Finding home: the doorbell

Cloudflare quick tunnels are free and need no account or domain, but they get a new hostname every time they start. On start-up the den publishes its current address to `dove.json` in a public repository. The app resolves it in three steps:

1. GitHub's contents API, which caches for about 60 s.
2. The raw file, which can be cached for up to 5 minutes and so may lag just after a restart.
3. The last address it knew.

### Staying up: the guardian

A Windows scheduled task runs `guardiano-tunnel.py` every 5 minutes, without a window. It probes the den *through the public tunnel*, not just on localhost. When the probe fails (the DNS name is gone, HTTP 530, and so on), it:

1. closes the stale `cloudflared`;
2. reruns the start-up script, which republishes the address;
3. logs the outcome without ever writing the address down.

Failure cases are simulated in `sorgenti/strumenti/prova_guardiano.py`.

One lesson learned the hard way: Windows tasks start at priority 7 ("below normal") and every child process inherits it. That starved the voice service, so the tasks now run at normal priority.

### Spending: reserve, call, settle

`reserve()` opens a `BEGIN IMMEDIATE` transaction, checks the month's spending against the profile's cap and books an estimate *before* the model is called. Afterwards the real cost replaces the estimate. If the outcome is unknown, the row is marked `unconfirmed` instead of being dropped. The app retries on its own only when a request provably never reached the den.

### Privacy

- The request handler's `log_message` is a no-op, so URLs, headers and conversations never reach a log.
- `/admin/status` is for the owner only. It uses a bearer token checked with a constant-time comparison and reports costs and error counts per profile and month, never conversation content.
- An authenticated `DELETE /api/data` lets the phone erase what the den stores for it.
- The wellbeing signal is opt-in. It sends a Telegram message that contains the profile's name and nothing else, and it never delays a reply.
- Each person gets their own APK. Installing an APK with a different code wipes the app's local state first.

### Android details

- `minSdk 26`, `targetSdk 35`, Java 8 sources, no AndroidX.
- The overlay is a special-use foreground service with `SYSTEM_ALERT_WINDOW`. It hides itself while the app is in front.
- Coco answers the system `ASSIST` intent, so it can be set as the phone's digital assistant.
- The daily phrase is a local notification scheduled with `JobScheduler` (09:00 by default). Opening it asks the den for a fresh phrase.
- The model may end a reply with one animation tag, such as `[[do: saludar]]`, which the app turns into a gesture. In December Coco wears a hat from a second sprite pack and learns a few extra tags.
- Sprites use a small *pet pack* format: `pet.json` plus a spritesheet. *Episodes* can be imported, validated, previewed, activated and rolled back.

### Testing

- `sorgenti/server/test_server.py` runs the den against a fake model API. `test_bienestar.py` and `test_companion_timers.py` cover the wellbeing signal and the timers.
- `sorgenti/strumenti/prova_guardiano.py` simulates tunnel failures for the guardian without touching anything real.
- `sorgenti/strumenti/prova_voce_veloce.py` runs against a fake ElevenLabs server, so the cloud voice is tested at zero cost.
- `sorgenti/strumenti/controlla_commit.py` is a pre-commit scanner for pairing codes, API keys and tunnel addresses. It never prints what it finds.

## Known issues

- **ANR risk in the scheduled job.** `CompanionJobs.onStartJob` opens the local store, dispatches reminders and posts the daily phrase on the main thread. On a heavily loaded device this can exceed Android's limit ("No response to onStartJob"). It has been seen once, on an emulator under memory pressure. The fix is to move the work to a background thread and call `jobFinished`.
- **Power is a single point of failure.** The den runs on a laptop. If the charger disconnects and the machine sleeps, Coco is unreachable until it wakes; after that, the guardian brings it back in about a minute.

## Repository layout

```
sorgenti/
  app/           Android app: manifest, Java sources, resources, pet packs
  server/        the den: server.py, tests, personalidad.example.md
  desktop/       Electron desktop-pet prototype
  strumenti/     build wrappers, icon generator, test harnesses, secret scanner
  build-apk.sh   the whole Android build
  compila.sh     wrapper: version, signing key, per-person configuration
voce-locale/     local voice service and the optional cloud voice
*.ps1, guardiano-tunnel.py   Windows start-up, guardian and health check
```

## Running your own

This repository is a snapshot of a personal deployment and is meant to be read first. Running it means recreating the private parts:

1. **Den.** Python 3.11, standard library only.
   - Set `ANTHROPIC_API_KEY` in the environment, never in a file.
   - Optional: `COCO_MONTHLY_CAP_USD` and `COCO_ADMIN_TOKEN`. For the wellbeing signal, also `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.
   - Create a profile with `python sorgenti/server/server.py add-pet --name Marta`. It prints the pairing code once and stores only its hash.
   - Start the den with `python sorgenti/server/server.py serve`.
2. **Tunnel and doorbell.** Install `cloudflared` and the GitHub CLI, create a public repository for `dove.json`, and replace `YOUR-GITHUB-USER` in the `.ps1` scripts.
3. **App.**
   - Copy `sorgenti/app/src/main/assets/config.example.json` to `config.json` and fill in the pairing code and your doorbell URL.
   - Build with `sorgenti/build-apk.sh`. You need Android platform 36, build-tools 35 and a JDK.
   - Without a release keystore, the script signs a preview APK with a throw-away key.
4. **Voice (optional).** See `voce-locale/`. You need your own voice sample, recorded with consent.

## About this repository

- This is a **public snapshot** of a private repository: a single commit, without history.
- The real user's name has been replaced with *Marta*.
- These are not included: voice recordings and generated audio, the private configuration, the persona file, logs, databases and delivery documents.
- Code comments and internal notes are in Italian; Coco itself speaks Spanish.

## License

© 2026. All rights reserved. The code is published so it can be read and discussed; please ask before reusing it.
Parts of the desktop prototype derive from MIT-licensed projects: see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
