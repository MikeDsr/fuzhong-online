/**
 * Where the NPCs go (Blender frame: x, y into campus, metres). Doors are where people go in and vanish
 * (the inside of the buildings is not modelled); gates lead off campus along a short straight line;
 * areas are where people stand, chat, wander or run. Door spots were picked on the walkable grid
 * (tools/navgrid.mjs) at the real entrances where the photos show them; the dormitory doors are GUESSES
 * (middle of the south face), as is which building the teachers work in (教学楼).
 */
export type PlaceKind = 'door' | 'gate' | 'area' | 'track';

export interface Place {
  id: string;
  name: string;
  kind: PlaceKind;
  at: [number, number];              // anchor: paths between places run anchor to anchor
  out?: [number, number];            // gate: the street side, walked to in a straight line, then gone
  rect?: [number, number, number, number];   // area: x0, y0, x1, y1 for spots and wandering
}

export const PLACES: Place[] = [
  { id: 'teach', name: '教学楼正门', kind: 'door', at: [49.12, 90.6] },
  { id: 'teach_r', name: '教学楼后门', kind: 'door', at: [49.12, 112.8] },
  { id: 'canteen', name: '餐厅', kind: 'door', at: [-141.5, 84.2] },
  { id: 'library', name: '图书馆', kind: 'door', at: [103.0, 48.5] },
  { id: 'dorm1', name: '1号学生公寓', kind: 'door', at: [-105.1, 17.4] },      // the small door beside the stair windows
  { id: 'dorm2', name: '2号学生公寓', kind: 'door', at: [-95.3, 19.0] },       // at the foot of the steps
  { id: 'dorm_g', name: '女生宿舍', kind: 'door', at: [-141.0, 47.3] },        // GUESS door
  { id: 'gate_n', name: '校门', kind: 'gate', at: [0.0, 2.5], out: [0.0, -13.0] },
  { id: 'gate_s', name: '南门', kind: 'gate', at: [-33.0, 254.5], out: [-34.6, 266.0] },
  { id: 'guard_n', name: '校门岗', kind: 'area', at: [2.5, 4.0], rect: [-3.5, 2.0, 5.0, 6.5] },
  { id: 'guard_s', name: '南门岗', kind: 'area', at: [-30.0, 252.5], rect: [-37.0, 250.5, -26.0, 254.0] },
  { id: 'porch', name: '教学楼门前', kind: 'area', at: [49.12, 77.5], rect: [36.0, 70.0, 62.0, 80.5] },
  { id: 'plaza', name: '五彩广场', kind: 'area', at: [49.12, 55.0], rect: [28.0, 30.0, 72.0, 70.0] },
  { id: 'lib_plaza', name: '图书馆前', kind: 'area', at: [88.0, 52.0], rect: [76.0, 40.0, 98.0, 64.0] },
  { id: 'rear', name: '教学楼后', kind: 'area', at: [49.12, 122.0], rect: [24.0, 116.5, 76.0, 136.0] },
  { id: 'garden', name: '园子', kind: 'area', at: [52.0, 173.8], rect: [24.0, 163.8, 82.0, 195.8] },
  { id: 'platform', name: '乒乓球台', kind: 'area', at: [-24.5, 31.0], rect: [-36.0, 29.0, -12.0, 36.0] },
  { id: 'courtside', name: '篮球场边', kind: 'area', at: [-100.5, 102.5], rect: [-103.0, 88.0, -98.0, 117.0] },
  { id: 'badside', name: '羽毛球场边', kind: 'area', at: [-111.0, 187.0], rect: [-115.0, 178.0, -108.0, 196.0] },
  { id: 'field', name: '操场', kind: 'area', at: [-47.5, 125.0], rect: [-70.0, 95.0, -25.0, 155.0] },
  { id: 'track', name: '跑道', kind: 'track', at: [-10.5, 110.0] },
  { id: 'gate_in', name: '校门内', kind: 'area', at: [0.0, 15.0], rect: [-14.0, 6.0, 14.0, 26.0] },
  { id: 'canteen_front', name: '餐厅门前', kind: 'area', at: [-134.0, 86.0], rect: [-150.0, 84.0, -118.0, 88.0] },
  { id: 'dorm_road', name: '宿舍楼前', kind: 'area', at: [-100.0, 22.0], rect: [-150.0, 17.0, -50.0, 28.0] },
  { id: 'east_road', name: '东侧路', kind: 'area', at: [-25.0, 24.0], rect: [-45.0, 20.0, -5.0, 28.0] },
  { id: 'lib_side', name: '图书馆南侧', kind: 'area', at: [115.0, 72.0], rect: [100.0, 66.0, 130.0, 80.0] },
  { id: 'west_road', name: '西侧路', kind: 'area', at: [92.0, 70.0], rect: [85.0, 20.0, 100.0, 110.0] },
];

export const PLACE: Record<string, Place> = Object.fromEntries(PLACES.map((p) => [p.id, p]));

/** The 400 m track (site plan): stadium centre line of a lane, Blender frame. */
export const TRACK = {
  centre: [-47.55, 124.95] as [number, number],
  axis: [-0.0282, -0.9996] as [number, number],    // along the straights
  straight: 84.39,
  rInner: 36.5,
  laneW: 1.22,
};

/** Point and running direction at distance s (anticlockwise, as races run) round lane `lane` (0 = inner). */
export function trackPoint(s: number, lane: number, out: { x: number; y: number; dx: number; dy: number }) {
  const { centre, axis, straight } = TRACK;
  const r = TRACK.rInner + (lane + 0.5) * TRACK.laneW;
  const half = straight / 2, arc = Math.PI * r, L = 2 * straight + 2 * arc;
  s = ((s % L) + L) % L;
  const ux = axis[0], uy = axis[1];                 // along
  const vx = -uy, vy = ux;                          // across
  let a: number, b: number, da: number, db: number;
  if (s < straight) { a = -half + s; b = -r; da = 1; db = 0; }
  else if (s < straight + arc) {
    const th = (s - straight) / r - Math.PI / 2;
    a = half + r * Math.cos(th); b = r * Math.sin(th); da = -Math.sin(th); db = Math.cos(th);
  } else if (s < 2 * straight + arc) { a = half - (s - straight - arc); b = r; da = -1; db = 0; }
  else {
    const th = (s - 2 * straight - arc) / r + Math.PI / 2;
    a = -half + r * Math.cos(th); b = r * Math.sin(th); da = -Math.sin(th); db = Math.cos(th);
  }
  out.x = centre[0] + ux * a + vx * b; out.y = centre[1] + uy * a + vy * b;
  out.dx = ux * da + vx * db; out.dy = uy * da + vy * db;
  return out;
}

export function trackLength(lane: number) {
  return 2 * TRACK.straight + 2 * Math.PI * (TRACK.rInner + (lane + 0.5) * TRACK.laneW);
}

/** Distance along lane `lane` of the point nearest to (x, y) (coarse search: good to ~0.5 m). */
export function trackNearest(x: number, y: number, lane: number) {
  const L = trackLength(lane), p = { x: 0, y: 0, dx: 0, dy: 0 };
  let best = 0, bd = Infinity;
  for (let s = 0; s < L; s += 0.5) {
    trackPoint(s, lane, p);
    const d = (p.x - x) ** 2 + (p.y - y) ** 2;
    if (d < bd) { bd = d; best = s; }
  }
  return best;
}
