# Coco Desktop 0.1

Coco cammina sulla scrivania di Windows/macOS, sopra le altre finestre, senza mai dare fastidio: i clic attraversano la finestra tranne che sul suo corpo.

Usa **lo stesso pacchetto pet** dell'app Android e del terminale Codex (`../app/src/main/assets/pets/coco/`) e **gli stessi audio ElevenLabs** (`../app/src/main/assets/voice/`). Un solo Coco, tre superfici.

## Avvio

```
cd desktop
npm install
npm start
```

Coco appare in basso a destra; l'icona nella tray (musetto verde) ha Mostra/Nascondi, Saluda, Duerme, Esci.

## Interazioni

- **Cursore sopra Coco** → card col nome, manina 🖐️.
- **Mano ferma vicino alla sua testa ~2 s** → si volta, saluta e dice «Miau. Estoy aquí, Marta».
- **Strofinare il cursore sul corpo** → carezza, cuoricini.
- **Clic** → saluto con voce. **Doppio clic** → il saluto lungo.
- **Trascina e lascia** → vola con la fisica e atterra (l'ombra resta a terra e si restringe: la "nuvoletta").
- Da solo: passeggia, corre, si siede, dorme (zzz), sbatte le palpebre, e ogni tanto manda un pensierino ❤️.

Meccanica della finestra e delle interazioni ricavata da RJ1107/desktop-pet e crafter-station/petdex (MIT) — vedi `../../ingegneria-graffetta.md`.
