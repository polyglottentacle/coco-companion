// Coco sulla scrivania: atlante del Codex Pet Contract + meccaniche del floater (ombra che levita,
// finestra solida solo sul corpo, mano "sentita" vicino alla testa, trascinamento con fisica).
import {buildAnimations, frameAt} from './petpack.js';

const host = window.coco;
const stage = document.getElementById('stage'), ctx = stage.getContext('2d');
const SCALE = 1.5, CELL_W = 192, CELL_H = 208, COLS = 8;
const W = CELL_W * SCALE, H = CELL_H * SCALE;
const WALK = 70, RUN = 230, GRAVITY = 1500, MARGIN = 40;
const EDGE = () => W / 2 + 16; // il corpo intero resta nello schermo, non solo il suo centro

const {manifest, sheet: sheetUrl, voice} = await host.call('pet:load');
const sheet = new Image(); sheet.src = sheetUrl; await sheet.decode();
const anims = buildAnimations(manifest, COLS, 9);
// Una traccia "sonno" locale del desktop: occhi chiusi della riga 5, lenta, in loop.
anims.sleep = {frames: [42, 43], durations: [1100, 1600], loopStart: 0, fallback: 'idle'}; // respiro del gatto addormentato (riga sonno nuova)

let width = 0, height = 0, ground = 0;
function resize() {
  const ratio = devicePixelRatio || 1;
  width = innerWidth; height = innerHeight; ground = height - 14;
  stage.style.width = `${width}px`; stage.style.height = `${height}px`; // il canvas combacia col monitor a QUALSIASI scala Windows
  stage.width = width * ratio; stage.height = height * ratio;
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
}
addEventListener('resize', resize); resize();

const pet = {x: Math.max(MARGIN + W, width * 0.72), alt: 0, vx: 0, vy: 0, facing: 1, mode: 'idle', left: 2.5, goal: 0, t: 0};
let animName = 'idle', animStart = performance.now();
const cursor = {x: -1, y: -1, down: false, moved: 0, strokes: 0, dwell: 0, lastX: 0, lastY: 0, vx: 0, vy: 0};
let solid = false, dragging = false, pressedOnPet = false, hovering = false, toggledAt = 0;
const particles = [];
const card = {alpha: 0};
const thought = {alpha: 0, next: 14};

/* Zone del corpo */
const petTop = () => ground - pet.alt - H;
const overPet = (x, y) => ((x - pet.x) / (W * 0.3)) ** 2 + ((y - (ground - pet.alt - H * 0.44)) / (H * 0.46)) ** 2 <= 1;
const byHead = (x, y) => Math.hypot(x - (pet.x + pet.facing * W * 0.1), y - (ground - pet.alt - H * 0.78)) < H * 0.32;

function setSolid(next) { if (next !== solid) { solid = next; toggledAt = performance.now(); host.call('overlay:ignore', !next); } }
function hand(emoji, fallback) {
  const canvas = Object.assign(document.createElement('canvas'), {width: 64, height: 64}), c = canvas.getContext('2d');
  c.font = '50px "Segoe UI Emoji", sans-serif'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(emoji, 32, 35);
  return `image-set(url(${canvas.toDataURL()}) 2x) 16 16, ${fallback}`;
}
const HANDS = {open: hand('🖐️', 'grab'), hold: hand('✊', 'grabbing')};
let shownHand = '';
function showHand(next) { if (next !== shownHand) { shownHand = next; stage.style.cursor = next ? HANDS[next] : ''; } }

function burst(kind, count) {
  for (let i = 0; i < count; i++) particles.push({kind, x: pet.x + (Math.random() - 0.5) * 50, y: petTop() + 14, vx: (Math.random() - 0.5) * 34, vy: -34 - Math.random() * 30, life: 1.6, age: 0});
}

/* Voce (gli stessi mp3 ElevenLabs dell'app Android) */
let playing = null;
function speak(name) {
  if (!voice[name]) return 0;
  playing?.pause(); playing = new Audio(voice[name]); playing.play().catch(() => {});
  return name === 'saludo' ? 6 : name === 'aqui' ? 3 : 7;
}

/* Comportamento */
function set(mode, seconds) { pet.mode = mode; pet.left = seconds; }
function go(mode, x) { pet.mode = mode; pet.goal = Math.max(EDGE(), Math.min(width - EDGE(), x)); pet.left = 25; }
function decide() {
  const roll = Math.random(), spot = () => MARGIN + W / 2 + Math.random() * (width - W - MARGIN * 2);
  if (roll < 0.26) return set('idle', 1.5 + Math.random() * 3);
  if (roll < 0.56) return go('walk', spot());
  if (roll < 0.73) return set('sit', 8 + Math.random() * 10);
  if (roll < 0.81) return set('sleep', 35 + Math.random() * 40);
  if (roll < 0.91) return go('run', spot());
  if (cursor.x >= 0 && Math.abs(cursor.x - pet.x) < 420) { pet.facing = Math.sign(cursor.x - pet.x) || 1; return set('wave', 2); }
  return set('idle', 2);
}

host.on('command', payload => {
  if (payload.type === 'wave') { set('wave', Math.max(2.5, speak('saludo'))); }
  else if (payload.type === 'sleep') set('sleep', 60);
});

/* Disegno */
const ANIM_OF = {idle: 'idle', sit: 'waiting', sleep: 'sleep', wave: 'wave', walk: 'running', run: 'running', held: 'waiting', fall: 'bounce'};
function draw(dt) {
  ctx.clearRect(0, 0, width, height);
  // L'ombra-nuvoletta: resta a terra e si restringe quando Coco si solleva — è lei la levitazione.
  const lift = Math.min(1, pet.alt / 160);
  ctx.beginPath(); ctx.ellipse(pet.x, ground + 1, W * 0.34 * (1 - lift * 0.5), 6 * (1 - lift * 0.5), 0, 0, 7);
  ctx.fillStyle = `rgba(0,0,0,${0.22 * (1 - lift * 0.6)})`; ctx.fill();

  const want = ANIM_OF[pet.mode] ?? 'idle';
  if (want !== animName) { animName = want; animStart = performance.now(); }
  let anim = anims[animName] ?? anims.idle;
  let f = frameAt(anim, performance.now() - animStart);
  if (f < 0) { animName = anim.fallback; animStart = performance.now(); anim = anims[animName] ?? anims.idle; f = frameAt(anim, 0); }
  // Il ritaglio rientra di 1px nella cella: scalando, il campionamento non "sanguina" dai fotogrammi vicini
  // (era quello il perimetro visibile su alcune pose e non su altre).
  const sx = (f % COLS) * CELL_W, sy = Math.floor(f / COLS) * CELL_H;
  const mirror = pet.facing < 0 && ['walk', 'run', 'fall'].includes(pet.mode);
  ctx.save();
  ctx.imageSmoothingQuality = 'high';
  if (mirror) { ctx.translate(pet.x, 0); ctx.scale(-1, 1); ctx.translate(-pet.x, 0); }
  ctx.drawImage(sheet, sx + 1, sy + 1, CELL_W - 2, CELL_H - 2, pet.x - W / 2, ground - pet.alt - H, W, H);
  ctx.restore();

  for (const p of particles) {
    ctx.globalAlpha = Math.max(0, 1 - p.age / p.life);
    ctx.font = p.kind === 'zzz' ? 'bold 17px "Segoe UI", sans-serif' : '17px "Segoe UI Emoji", sans-serif';
    ctx.textAlign = 'center'; ctx.fillStyle = '#6d7fa8';
    ctx.fillText({heart: '❤️', zzz: 'z', star: '✨'}[p.kind], p.x, p.y);
  }
  ctx.globalAlpha = 1;

  // Nuvoletta di pensiero: un richiamo discreto quando nessuno lo considera.
  if ((thought.next -= dt) <= 0 && !hovering && (pet.mode === 'idle' || pet.mode === 'sit')) { thought.next = 22 + Math.random() * 16; thought.alpha = 1; }
  if (thought.alpha > 0.02) {
    thought.alpha = Math.max(0, thought.alpha - dt / 4);
    const x = pet.x + pet.facing * W * 0.26, y = petTop() - 12;
    ctx.globalAlpha = Math.min(1, thought.alpha * 2);
    ctx.beginPath(); ctx.arc(x, y - 16, 16, 0, 7); ctx.arc(x - 10 * pet.facing, y + 3, 4.5, 0, 7);
    ctx.fillStyle = 'rgba(255,253,248,.96)'; ctx.fill();
    ctx.font = '16px "Segoe UI Emoji", sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText('❤️', x, y - 15);
    ctx.globalAlpha = 1;
  }

  // La card col nome mentre il cursore riposa su di lui.
  card.alpha += ((hovering && !dragging ? 1 : 0) - card.alpha) * Math.min(1, dt * 10);
  if (card.alpha > 0.02) {
    const w = 170, h = 46, x = Math.max(8, Math.min(width - w - 8, pet.x - w / 2)), y = petTop() - h - 12;
    ctx.globalAlpha = card.alpha;
    ctx.beginPath(); ctx.roundRect(x, y, w, h, 12); ctx.fillStyle = 'rgba(23,62,53,.9)'; ctx.fill();
    ctx.fillStyle = '#fff'; ctx.font = '600 13px "Segoe UI", sans-serif'; ctx.textAlign = 'left'; ctx.textBaseline = 'alphabetic';
    ctx.fillText(manifest.displayName || 'Coco', x + 12, y + 19);
    ctx.fillStyle = 'rgba(255,255,255,.75)'; ctx.font = '11px "Segoe UI", sans-serif';
    ctx.fillText(manifest.description || '', x + 12, y + 35);
    ctx.globalAlpha = 1;
  }
}

/* Ciclo */
let last = performance.now(), zzzIn = 0;
function frame(now) {
  const dt = Math.min(0.05, (now - last) / 1000); last = now;
  pet.t += dt; pet.left -= dt;
  const attended = cursor.x >= 0 && !cursor.down && !dragging && byHead(cursor.x, cursor.y);
  cursor.dwell = attended && !['sleep', 'held', 'fall', 'wave'].includes(pet.mode) && pet.alt === 0 ? cursor.dwell + dt : 0;
  // Solida SOLO sul corpo: la mano vicino alla testa viene comunque sentita (i movimenti arrivano
  // anche da fantasma), ma i tuoi clic lì intorno passano al desktop e non ti intralciano.
  if (cursor.x >= 0 && !dragging) { hovering = overPet(cursor.x, cursor.y); setSolid(hovering); }
  if (cursor.dwell > 2.2) { // la mano ferma vicino alla testa: si volta e saluta
    cursor.dwell = 0; burst('heart', 3);
    pet.facing = Math.sign(cursor.x - pet.x) || pet.facing;
    set('wave', Math.max(2.2, speak('aqui')));
  }
  showHand(dragging ? 'hold' : cursor.x >= 0 && (hovering || byHead(cursor.x, cursor.y)) ? 'open' : '');

  if (pet.mode === 'held') { /* la posizione la detta il mouse */ }
  else if (pet.alt > 0 || pet.vy > 0) {
    pet.vy -= GRAVITY * dt; pet.alt += pet.vy * dt; pet.x += pet.vx * dt;
    pet.x = Math.max(EDGE(), Math.min(width - EDGE(), pet.x));
    if (pet.alt <= 0) { pet.alt = 0; pet.vy = 0; pet.vx = 0; set('idle', 0.8); }
  } else if (pet.mode === 'walk' || pet.mode === 'run') {
    const speed = (pet.mode === 'run' ? RUN : WALK) * SCALE * 0.8;
    const gap = pet.goal - pet.x;
    if (attended) set('idle', 0.5); // si ferma per la mano
    else if (Math.abs(gap) <= speed * dt + 1) { pet.x = pet.goal; set('idle', 1); }
    else { pet.facing = Math.sign(gap); pet.x += pet.facing * speed * dt; }
  } else if (pet.mode === 'sleep') {
    if ((zzzIn -= dt) <= 0) { zzzIn = 1.2; particles.push({kind: 'zzz', x: pet.x + pet.facing * 36, y: petTop() + 26, vx: 9 * pet.facing, vy: -24, life: 2.2, age: 0}); }
  }
  if (attended && (pet.mode === 'idle' || pet.mode === 'sit')) pet.left = Math.max(pet.left, 0.3);
  if (pet.left <= 0 && pet.alt === 0 && pet.mode !== 'held') decide();

  for (const p of particles) { p.age += dt; p.x += p.vx * dt; p.y += p.vy * dt; }
  for (let i = particles.length - 1; i >= 0; i--) if (particles[i].age >= particles[i].life) particles.splice(i, 1);
  draw(dt);
  requestAnimationFrame(frame);
}

/* Mouse */
addEventListener('mousemove', e => {
  const dx = e.clientX - cursor.lastX, dy = e.clientY - cursor.lastY;
  cursor.vx = dx * 60; cursor.vy = dy * 60; cursor.lastX = cursor.x = e.clientX; cursor.lastY = cursor.y = e.clientY;
  hovering = overPet(e.clientX, e.clientY);
  if (pressedOnPet && !dragging && (cursor.moved += Math.hypot(dx, dy)) > 6) { dragging = true; set('held', 999); }
  if (dragging) { pet.x = Math.max(EDGE(), Math.min(width - EDGE(), e.clientX)); pet.alt = Math.max(0, ground - e.clientY - H * 0.5); }
  else if (hovering && !cursor.down && (cursor.strokes += Math.hypot(dx, dy)) > 260) { // strofinare il cursore è una carezza
    cursor.strokes = 0; burst('heart', 2);
    if (pet.mode !== 'sleep') set('wave', 1.4);
  }
  if (!hovering) cursor.strokes = 0;
  setSolid(dragging || hovering);
});
addEventListener('mousedown', e => { if (e.button === 0) { cursor.down = true; cursor.moved = 0; pressedOnPet = overPet(e.clientX, e.clientY); } });
addEventListener('mouseup', e => {
  cursor.down = false;
  if (dragging) { dragging = false; pet.vx = Math.max(-600, Math.min(600, cursor.vx)); pet.vy = Math.max(0, Math.min(500, -cursor.vy)); set('fall', 6); }
  else if (pressedOnPet && e.button === 0) {
    if (pet.mode === 'sleep') set('idle', 1); // un clic sveglia chi dorme
    else { pet.facing = Math.sign(cursor.x - pet.x) || pet.facing; set('wave', Math.max(2.2, speak('aqui'))); }
  }
  pressedOnPet = false;
});
addEventListener('dblclick', e => { if (overPet(e.clientX, e.clientY)) set('wave', Math.max(2.5, speak('saludo'))); });
// Lo scambio solido/fantasma fa segnalare al sistema un'uscita del mouse che non c'è stata: va ignorata.
document.addEventListener('mouseleave', () => { if (performance.now() - toggledAt > 250) cursor.x = -1; });

requestAnimationFrame(frame);
