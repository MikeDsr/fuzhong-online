/**
 * Work on the page's own thread while the game goes on (the interiors unpack after the start). It is done in small steps: up to
 * 10 ms at a time while nothing is drawn (behind the opening), and once the game draws, about 4 ms after each frame, so that whoever
 * enters quickly does not stutter at the gate (owner 2026-12-22). While the menu is open nobody walks: then it goes on as fast as behind
 * the opening, so that less is left for the walk (owner 2026-12-24: walking stuttered while the insides were still unpacking).
 */
let drawn = -1e9;
/** The game drew a frame (main.ts); walking: it is being played, not the menu. */
export function frameDrawn(walking: boolean) { drawn = walking ? performance.now() : -1e9; }
const playing = () => performance.now() - drawn < 300;
const later = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));

/** Lets the page draw and answer before the next piece of work. */
export async function pause() {
  if (playing()) await Promise.race([new Promise<void>((r) => requestAnimationFrame(() => r())), later(100)]);
  await later(0);                                        // (after the frame, not in it)
}

/** Until the graphics card has done what it was sent (at most half a second): else pictures and models pile up there, and the first frames wait. */
export async function settle(gl: WebGL2RenderingContext) {
  const done = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0);
  if (!done) return;
  gl.flush();
  const t = performance.now();
  do await pause();
  while (performance.now() - t < 500 && gl.clientWaitSync(done, 0, 0) === gl.TIMEOUT_EXPIRED);
  gl.deleteSync(done);
}

/** Pauses only when the work has gone on for longer than its share since the last pause. */
export function breather() {
  let t = performance.now();
  return async () => { if (performance.now() - t > (playing() ? 3 : 10)) { await pause(); t = performance.now(); } };
}
