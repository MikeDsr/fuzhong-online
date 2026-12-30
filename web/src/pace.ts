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

/**
 * While the loading page is up nothing is played, so the start-up work only steps aside for a moment: a message to oneself instead of a timer
 * (timers are never shorter than 4 ms, and there are thousands of steps), and two pictures may be on their way to the graphics card instead of
 * waiting for each (owner 2026-12-30: the bar stood at 93 % for 7-16 s; most of it was this waiting).
 */
let hurry = false;
export function startUp(on: boolean) { hurry = on; }
export const hurried = () => hurry;
const channel = new MessageChannel(), waiting: (() => void)[] = [];
channel.port1.onmessage = () => waiting.shift()?.();
const soon = () => new Promise<void>((r) => { waiting.push(r); channel.port2.postMessage(0); });

/** Lets the page draw and answer before the next piece of work. */
export async function pause() {
  if (hurry) return soon();
  if (playing()) await Promise.race([new Promise<void>((r) => requestAnimationFrame(() => r())), later(100)]);
  await later(0);                                        // (after the frame, not in it)
}

/** Until the graphics card has done what it was sent (at most half a second): else pictures and models pile up there, and the first frames wait. */
export async function settle(gl: WebGL2RenderingContext, most = hurry ? 2 : 0) {
  const done = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0);
  if (!done) return;
  gl.flush();
  sent.push(done);
  const t = performance.now();
  await pause();
  for (; ;) {
    while (sent.length && gl.clientWaitSync(sent[0], 0, 0) !== gl.TIMEOUT_EXPIRED) gl.deleteSync(sent.shift()!);
    if (sent.length <= most || performance.now() - t > 500) break;
    await (hurry ? later(1) : pause());
  }
}
const sent: WebGLSync[] = [];

/** Pauses only when the work has gone on for longer than its share since the last pause. */
export function breather() {
  let t = performance.now();
  return async () => { if (performance.now() - t > (playing() ? 3 : 10)) { await pause(); t = performance.now(); } };
}

/**
 * No more than two pictures on their way to the graphics card at a time. Without it a quick processor sends three or four ahead, then waits
 * for all of them at once: on a Radeon 610M frames of 14 ms with one of 50-70 ms among every ten or so, and the view 0.1 s behind the mouse.
 * With it (measured there): the longest 30 ms, the mouse 0.03 s, as many or more pictures a second.
 */
export class InFlight {
  private sent: { sync: WebGLSync; at: number }[] = [];
  constructor(private gl: WebGL2RenderingContext, private most = 2) {}
  /** May the next one be drawn? */
  get free() {
    const l = this.sent, gl = this.gl;
    while (l.length && (gl.clientWaitSync(l[0].sync, 0, 0) !== gl.TIMEOUT_EXPIRED || performance.now() - l[0].at > 250)) gl.deleteSync(l.shift()!.sync);      // (0.25 s: never stuck on one that gets lost)
    return l.length < this.most;
  }
  /** One has just been sent. */
  drawn() {
    const sync = this.gl.fenceSync(this.gl.SYNC_GPU_COMMANDS_COMPLETE, 0);
    if (sync) { this.sent.push({ sync, at: performance.now() }); this.gl.flush(); }
  }
}
