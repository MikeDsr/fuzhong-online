/**
 * Walking and running, shared by the player and the NPCs. One stride cycle (two steps) per 2 pi of
 * phase; the phase advances with the distance walked, so feet do not slide. Knees bend while a leg swings
 * forward and stay nearly straight while it carries the body; elbows bend more as the pace rises; a
 * runner leans a little forward. Angles in radians, as rotation.x of the joints (positive: the limb's
 * end moves forward); bob is metres up, lean tips the whole body forward.
 */
export interface Joints {
  hipL: number; hipR: number; kneeL: number; kneeR: number;
  shL: number; shR: number; elL: number; elR: number;
  bob: number; lean: number;
}

export const newJoints = (): Joints => ({ hipL: 0, hipR: 0, kneeL: 0, kneeR: 0, shL: 0, shR: 0, elL: 0, elR: 0, bob: 0, lean: 0 });

const smooth = (a: number, b: number, x: number) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

/** How fast the phase turns at this ground speed (rad/s). */
export function strideRate(speed: number) {
  const r = smooth(2.2, 3.4, speed);
  const cycle = 1.35 + r * 1.2;                // metres per two steps: 1.35 walking, 2.55 running
  return (2 * Math.PI * speed) / cycle;
}

export function gait(phase: number, speed: number, idle: number, out: Joints): Joints {
  if (speed < 0.05) {                           // standing: weight shifts, arms hang with a slight bend
    const b = Math.sin(idle * 0.9) * 0.025;
    out.hipL = b; out.hipR = -b; out.kneeL = -0.04; out.kneeR = -0.04;
    out.shL = 0.04 + b; out.shR = 0.04 - b; out.elL = 0.14; out.elR = 0.14;
    out.bob = 0; out.lean = 0;
    return out;
  }
  const r = smooth(2.2, 3.4, speed);           // 0 walking .. 1 running
  const A = (0.3 + 0.07 * Math.min(speed, 2)) * (1 - r) + 0.62 * r;          // hip swing
  const K = 0.65 * (1 - r) + 1.5 * r, K0 = 0.06 * (1 - r) + 0.3 * r;          // knee
  const S = 0.32 * (1 - r) + 0.7 * r;                                          // shoulder swing
  const E0 = 0.2 * (1 - r) + 1.35 * r, E = 0.22 * (1 - r) + 0.15 * r;         // elbow
  const s = Math.sin(phase), c = Math.cos(phase);
  const swing = (x: number) => Math.pow(Math.max(0, x), 1.4);
  out.hipL = A * s; out.hipR = -A * s;
  out.kneeL = -(K0 + K * swing(c)); out.kneeR = -(K0 + K * swing(-c));
  out.shL = -S * s; out.shR = S * s;
  out.elL = E0 + E * Math.max(0, -s); out.elR = E0 + E * Math.max(0, s);
  out.bob = (0.5 + 0.5 * Math.cos(2 * phase)) * (0.035 * (1 - r) + 0.06 * r) - 0.01;
  out.lean = 0.04 * (1 - r) + 0.2 * r;
  return out;
}
