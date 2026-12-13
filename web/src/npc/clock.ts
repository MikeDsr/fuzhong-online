/**
 * The shared clock: Beijing time (UTC+8) as seconds since 1970, the same moment for every player
 * (multiplayer later). There is no strict timetable (owner): npc/brain.ts only leans a little on the hour.
 * For checks, ?t=09:45 in the address pins the clock to that time of day.
 */
export const DAY = 86400;

const pinned = (() => {
  const m = /[?&]t=(\d{1,2}):(\d{2})/.exec(location.search);
  return m ? Number(m[1]) * 3600 + Number(m[2]) * 60 : null;
})();
const start = performance.now();

/** Seconds since 1970 in Beijing time (pinned: a fixed day at the given time, running on). */
export function nowT(): number {
  if (pinned !== null) return 20000 * DAY + pinned + (performance.now() - start) / 1000;
  return Date.now() / 1000 + 8 * 3600;
}

/** "HH:MM" of a time. */
export function clockText(T: number) {
  const t = ((T % DAY) + DAY) % DAY;
  return `${String(Math.floor(t / 3600)).padStart(2, '0')}:${String(Math.floor(t / 60) % 60).padStart(2, '0')}`;
}

/** Deterministic random numbers: the same inputs give the same numbers on every client. */
export function hash(...xs: number[]): number {
  let h = 0x811c9dc5;
  for (const x of xs) {
    let v = Math.floor(x) | 0;
    for (let i = 0; i < 4; i++) {
      h ^= v & 255;
      h = Math.imul(h, 0x01000193);
      v >>>= 8;
    }
  }
  h ^= h >>> 15; h = Math.imul(h, 0x2c1b3c6d); h ^= h >>> 12; h = Math.imul(h, 0x297a2d39); h ^= h >>> 15;
  return (h >>> 0) / 4294967296;
}
