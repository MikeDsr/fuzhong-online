/**
 * Work on the page's own thread while the game goes on (the interiors unpack after the start). It is done in small steps: up to
 * 10 ms at a time while nothing is drawn (behind the opening), and once the game draws, about 4 ms after each frame, so that whoever
 * enters quickly does not stutter at the gate (owner 2026-12-22).
 */
let drawn = -1e9;
/** The game drew a frame (main.ts). */
export function frameDrawn() { drawn = performance.now(); }
const playing = () => performance.now() - drawn < 300;
const later = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));

/** Lets the page draw and answer before the next piece of work. */
export async function pause() {
  if (playing()) await Promise.race([new Promise<void>((r) => requestAnimationFrame(() => r())), later(100)]);
  await later(0);                                        // (after the frame, not in it)
}

/** Pauses only when the work has gone on for longer than its share since the last pause. */
export function breather() {
  let t = performance.now();
  return async () => { if (performance.now() - t > (playing() ? 4 : 10)) { await pause(); t = performance.now(); } };
}
