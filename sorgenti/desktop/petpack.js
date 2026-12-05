// Lettore del Codex Pet Contract in JavaScript — stessa semantica di PetPack.java (e di codex-rs model.rs):
// righe standard, durate ufficiali, gesti che si ripetono tre volte e poi tornano al riposo,
// animazioni personalizzate dal blocco "animations" del pet.json.
const MAX_FRAMES = 256, MAX_FPS = 60;

const idleAnim = () => ({frames: [0, 1, 2, 3, 4, 5], durations: [1680, 660, 660, 840, 840, 1920], loopStart: 0, fallback: 'idle'});

function rowAnim(row, count, dur, last, cols) {
  const frames = [], durations = [];
  for (let i = 0; i < count; i++) { frames.push(row * cols + i); durations.push(i === count - 1 ? last : dur); }
  return {frames, durations, loopStart: 0, fallback: 'idle'};
}

function settleIntoIdle(anim, idle) {
  const n = anim.frames.length;
  anim.frames = [...anim.frames, ...anim.frames, ...anim.frames, ...idle.frames];
  anim.durations = [...anim.durations, ...anim.durations, ...anim.durations, ...idle.durations];
  anim.loopStart = n * 3;
}

const DEFAULTS = [
  ['running-right', 1, 8, 120, 220], ['running-left', 2, 8, 120, 220], ['waving', 3, 4, 140, 280],
  ['jumping', 4, 5, 140, 280], ['failed', 5, 8, 140, 240], ['waiting', 6, 6, 150, 260],
  ['running', 7, 6, 120, 220], ['review', 8, 6, 150, 280], ['move_right', 1, 8, 120, 220],
  ['move_left', 2, 8, 120, 220], ['wave', 3, 4, 140, 280], ['bounce', 4, 5, 140, 280], ['sad', 5, 8, 140, 240]
];

export function buildAnimations(manifest, cols = 8, rows = 9) {
  const frameCount = cols * rows;
  const out = {};
  for (const [name, spec] of Object.entries(manifest.animations ?? {})) {
    const frames = (spec.frames ?? []).map(Number);
    if (!frames.length || frames.some(f => !(f >= 0 && f < frameCount))) continue;
    const fps = spec.fps ?? 8;
    if (!(fps > 0 && fps <= MAX_FPS)) continue;
    const dur = Math.max(1, Math.round(1000 / fps));
    out[name] = {frames, durations: frames.map(() => dur), loopStart: (spec.loop ?? true) ? 0 : -1, fallback: spec.fallback || 'idle'};
  }
  const idle = out.idle ?? idleAnim();
  delete out.idle;
  for (const [name, row, count, dur, last] of DEFAULTS) {
    const custom = name in out;
    const anim = custom ? out[name] : rowAnim(row, count, dur, last, cols);
    if (name === 'running' || name === 'waiting' || name === 'failed') anim.loopStart = 0;
    else if (name === 'review') settleIntoIdle(anim, idle);
    else if (!custom) settleIntoIdle(anim, idleAnim());
    out[name] = anim;
  }
  out.idle = idle;
  return out;
}

/** Indice sprite al tempo trascorso (ms); -1 se la traccia è finita senza loop. */
export function frameAt(anim, elapsed) {
  let t = 0;
  for (let i = 0; i < anim.frames.length; i++) { t += anim.durations[i]; if (elapsed < t) return anim.frames[i]; }
  if (anim.loopStart < 0) return -1;
  let tail = 0;
  for (let i = anim.loopStart; i < anim.frames.length; i++) tail += anim.durations[i];
  if (tail <= 0) return anim.frames[anim.frames.length - 1];
  let extra = (elapsed - t) % tail;
  for (let i = anim.loopStart; i < anim.frames.length; i++) { extra -= anim.durations[i]; if (extra < 0) return anim.frames[i]; }
  return anim.frames[anim.frames.length - 1];
}
