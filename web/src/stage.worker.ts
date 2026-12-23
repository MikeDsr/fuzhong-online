/** stage.ts in a thread of its own (intro.ts talks to it). */
import { Stage, type StageOptions, type Sketch } from './stage';

type In = { t: 'open'; canvas: OffscreenCanvas; o: StageOptions } | { t: 'resize'; w: number; h: number; dpr: number } | { t: 'pointer'; x: number; y: number }
  | { t: 'enter' } | { t: 'ready' } | { t: 'sketch'; k: Sketch } | { t: 'show'; i: number; ph: number } | { t: 'close' };
const me = self as unknown as { onmessage: (e: MessageEvent<In>) => void; postMessage(m: unknown): void };
let s: Stage | null = null;
me.onmessage = ({ data: m }) => {
  if (m.t === 'open') { try { s = new Stage(m.canvas, m.o, (x) => me.postMessage(x)); } catch (e) { me.postMessage({ t: 'fail', e: String(e) }); } }
  else if (m.t === 'resize') s?.resize(m.w, m.h, m.dpr);
  else if (m.t === 'pointer') s?.pointer(m.x, m.y);
  else if (m.t === 'ready') s?.ready();
  else if (m.t === 'enter') void s?.enter();
  else if (m.t === 'sketch') s?.setSketch(m.k);
  else if (m.t === 'show') s?.show(m.i, m.ph);
  else if (m.t === 'close') { s?.dispose(); s = null; }
};
