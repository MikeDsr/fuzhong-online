/**
 * 和平附中: every number of the game in one place. Nothing here knows how a thing looks (models.ts) or how it is drawn, and
 * nothing there knows these numbers: weapons can be renamed, re-tuned or swapped here alone. Lengths in metres, times in seconds.
 */
export type AmmoKind = 'light' | 'mid' | 'heavy';
export type WeaponId = 'pistol' | 'smg' | 'ar' | 'shotgun' | 'dmr' | 'sniper';

export interface Weapon {
  id: WeaponId; name: string; kind: string; ammo: AmmoKind;
  slot: 'main' | 'side';
  dmg: number;               // per hit on the body, unprotected (干爽值 of 100)
  head: number; limb: number;                       // factors
  rpm: number; auto: boolean; pellets: number;
  mag: number; reload: number;                      // the full change of the tank
  perRound?: boolean;                               // filled one by one (reload = time for each)
  speed: number; size: number; drop: number;                      // water leaves at speed, falls with drop (m/s2)
  near: number; far: number; farDmg: number;        // full damage up to near, down to farDmg at far; beyond far it is spray
  hip: number; ads: number; bloom: number; bloomMax: number;    // spread (radians): from the hip, aimed; added per shot, at most
  kick: number; side: number; settle: number;       // recoil per shot (radians up / to the sides), how fast the hand brings it back (1/s)
  adsTime: number; move: number;                    // raising it to the eye; walking speed factor with it
  scopes: number[];                                 // the sights it takes (magnifications); the first is the one it has
  sound: number;                                    // how far it is heard
  len: number;                                      // shoulder to nozzle, for the pose and where the water starts
}

export const WEAPONS: Record<WeaponId, Weapon> = {
  pistol: { id: 'pistol', name: '小黄鸭手枪', kind: '滋水手枪', ammo: 'light', slot: 'side', dmg: 17, head: 1.6, limb: 0.8, rpm: 380, auto: false, pellets: 1,
    mag: 15, reload: 1.6, speed: 120, drop: 6, size: 0.03, near: 14, far: 45, farDmg: 9, hip: 0.022, ads: 0.007, bloom: 0.008, bloomMax: 0.04,
    kick: 0.017, side: 0.006, settle: 9, adsTime: 0.16, move: 1, scopes: [1], sound: 45, len: 0.3 },
  smg: { id: 'smg', name: '蜂鸟 S9', kind: '冲锋水枪', ammo: 'light', slot: 'main', dmg: 15, head: 1.5, limb: 0.85, rpm: 820, auto: true, pellets: 1,
    mag: 35, reload: 2.1, speed: 145, drop: 5, size: 0.03, near: 18, far: 60, farDmg: 8, hip: 0.021, ads: 0.007, bloom: 0.0035, bloomMax: 0.035,
    kick: 0.0062, side: 0.0044, settle: 8, adsTime: 0.2, move: 0.98, scopes: [1, 3], sound: 55, len: 0.55 },
  ar: { id: 'ar', name: '骤雨 A4', kind: '连发水枪', ammo: 'mid', slot: 'main', dmg: 21, head: 1.8, limb: 0.85, rpm: 650, auto: true, pellets: 1,
    mag: 30, reload: 2.4, speed: 200, drop: 4.5, size: 0.03, near: 35, far: 130, farDmg: 13, hip: 0.026, ads: 0.0036, bloom: 0.0038, bloomMax: 0.04,
    kick: 0.0095, side: 0.005, settle: 6.5, adsTime: 0.26, move: 0.95, scopes: [1, 3, 6], sound: 85, len: 0.78 },
  shotgun: { id: 'shotgun', name: '瀑布 M12', kind: '高压喷枪', ammo: 'heavy', slot: 'main', dmg: 13, head: 1.3, limb: 0.9, rpm: 75, auto: false, pellets: 9,
    mag: 5, reload: 0.62, perRound: true, speed: 110, drop: 7, size: 0.025, near: 7, far: 26, farDmg: 3, hip: 0.052, ads: 0.04, bloom: 0, bloomMax: 0,
    kick: 0.052, side: 0.012, settle: 5, adsTime: 0.24, move: 0.95, scopes: [1], sound: 80, len: 0.8 },
  dmr: { id: 'dmr', name: '清泉 K7', kind: '连狙水枪', ammo: 'mid', slot: 'main', dmg: 34, head: 2.0, limb: 0.85, rpm: 260, auto: false, pellets: 1,
    mag: 12, reload: 2.7, speed: 280, drop: 4, size: 0.035, near: 70, far: 200, farDmg: 26, hip: 0.045, ads: 0.0016, bloom: 0.012, bloomMax: 0.04,
    kick: 0.021, side: 0.005, settle: 5, adsTime: 0.3, move: 0.92, scopes: [3, 6, 1], sound: 100, len: 0.9 },
  sniper: { id: 'sniper', name: '长河 98', kind: '长管水枪', ammo: 'heavy', slot: 'main', dmg: 88, head: 2.6, limb: 0.8, rpm: 40, auto: false, pellets: 1,
    mag: 5, reload: 3.0, speed: 400, drop: 3.6, size: 0.05, near: 120, far: 260, farDmg: 74, hip: 0.05, ads: 0.0008, bloom: 0.05, bloomMax: 0.05,
    kick: 0.055, side: 0.004, settle: 5.5, adsTime: 0.36, move: 0.9, scopes: [6, 3], sound: 130, len: 1.02 },
};
export const WEAPON_IDS = Object.keys(WEAPONS) as WeaponId[];

export const AMMO: Record<AmmoKind, { name: string; box: number; max: number }> = {
  light: { name: '小水瓶', box: 40, max: 240 },
  mid: { name: '大水瓶', box: 40, max: 240 },
  heavy: { name: '高压水罐', box: 10, max: 60 },
};

export type HealId = 'towel' | 'dryer' | 'clinic' | 'tea';
/** to: brings 干爽值 up to this at most; add: by this much; boost: 能量 (quicker, and slowly dry again). */
export const HEALS: Record<HealId, { name: string; time: number; add: number; to: number; boost: number; max: number; note: string }> = {
  towel: { name: '毛巾', time: 2.6, add: 18, to: 75, boost: 0, max: 15, note: '擦干一点，最多到 75' },
  dryer: { name: '吹风机', time: 4.6, add: 100, to: 75, boost: 0, max: 4, note: '吹到 75' },
  clinic: { name: '校医箱', time: 6.5, add: 100, to: 100, boost: 0, max: 2, note: '恢复到 100' },
  tea: { name: '热奶茶', time: 3, add: 0, to: 100, boost: 45, max: 5, note: '补充能量：慢慢变干，跑得更快' },
};
export type ThrowId = 'balloon' | 'chalk';
export const THROWS: Record<ThrowId, { name: string; fuse: number; r: number; dmg: number; last: number; max: number }> = {
  balloon: { name: '水球', fuse: 3.2, r: 6, dmg: 95, last: 0, max: 4 },            // bursts where it first lands hard, or after the fuse
  chalk: { name: '粉笔灰', fuse: 1.6, r: 4.6, dmg: 0, last: 14, max: 4 },           // a cloud nobody sees through
};
/** 马甲 / 头盔 per level: the share of the water kept out, how much they take. */
export const COAT = [{ name: '', cut: 0, hp: 0 }, { name: '防水马甲', cut: 0.3, hp: 110 }, { name: '反光马甲', cut: 0.4, hp: 170 }, { name: '钓鱼马甲', cut: 0.52, hp: 230 }];
export const HAT = [{ name: '', cut: 0, hp: 0 }, { name: '浴帽', cut: 0.3, hp: 60 }, { name: '骑行头盔', cut: 0.42, hp: 110 }, { name: '安全帽', cut: 0.55, hp: 170 }];
export const BAG = [{ name: '', k: 1 }, { name: '单肩书包', k: 1.5 }, { name: '双肩书包', k: 2 }];     // k: how much more ammunition and medicine fits

/** What can lie about. key: unique; n: how many at once. */
export type ItemKey = `w:${WeaponId}` | `a:${AmmoKind}` | `h:${HealId}` | `t:${ThrowId}` | 'coat1' | 'coat2' | 'coat3' | 'hat1' | 'hat2' | 'hat3' | 'bag1' | 'bag2' | 's:1' | 's:3' | 's:6';
export function itemName(k: ItemKey): string {
  const [a, b] = k.split(':');
  if (a === 'w') return WEAPONS[b as WeaponId].name;
  if (a === 'a') return AMMO[b as AmmoKind].name;
  if (a === 'h') return HEALS[b as HealId].name;
  if (a === 't') return THROWS[b as ThrowId].name;
  if (a === 's') return b === '1' ? '红点镜' : `${b} 倍镜`;
  const l = Number(k.slice(-1));
  return k.startsWith('coat') ? COAT[l].name : k.startsWith('hat') ? HAT[l].name : BAG[l].name;
}
/** 0 common .. 3 rare: the colour of the ring under it. */
export function itemRank(k: ItemKey): number {
  if (k === 'w:sniper' || k === 'coat3' || k === 'hat3' || k === 'h:clinic' || k === 's:6') return 3;
  if (k === 'w:ar' || k === 'w:dmr' || k === 'coat2' || k === 'hat2' || k === 'bag2' || k === 's:3' || k === 'h:dryer') return 2;
  if (k.startsWith('w:') || /^(coat|hat|bag)/.test(k) || k === 'h:tea' || k.startsWith('t:')) return 1;
  return 0;
}

type Table = [ItemKey, number][];
/** What lies on one spot: one draw from the table; a weapon brings two boxes of its ammunition with it. */
const COMMON: Table = [['w:pistol', 3], ['w:smg', 9], ['w:ar', 8], ['w:shotgun', 7], ['w:dmr', 3], ['a:light', 7], ['a:mid', 8], ['a:heavy', 5], ['h:towel', 12], ['h:tea', 6],
  ['h:dryer', 4], ['t:balloon', 7], ['t:chalk', 5], ['coat1', 8], ['coat2', 4], ['hat1', 8], ['hat2', 4], ['bag1', 6], ['bag2', 3], ['s:3', 4]];
const GYM: Table = [['w:sniper', 4], ['w:dmr', 7], ['w:ar', 9], ['w:smg', 5], ['w:shotgun', 5], ['a:mid', 9], ['a:heavy', 7], ['a:light', 4], ['h:towel', 9], ['h:tea', 7], ['h:clinic', 1.5],
  ['t:balloon', 8], ['coat2', 7], ['coat3', 1.5], ['hat2', 7], ['hat3', 1.5], ['bag2', 5], ['s:3', 5], ['s:6', 3]];
const FOOD: Table = [['h:tea', 16], ['h:towel', 14], ['h:dryer', 7], ['h:clinic', 2], ['w:smg', 8], ['w:shotgun', 9], ['w:ar', 5], ['a:light', 7], ['a:heavy', 6], ['a:mid', 5],
  ['coat1', 6], ['coat2', 4], ['hat1', 6], ['hat2', 4], ['bag1', 5], ['t:balloon', 6], ['t:chalk', 5]];
export const LOOT = { common: COMMON, gym: GYM, food: FOOD };
export const AIRDROP: [ItemKey, number][] = [['w:sniper', 1], ['a:heavy', 20], ['s:6', 1], ['coat3', 1], ['hat3', 1], ['h:clinic', 1], ['h:tea', 2], ['t:balloon', 2]];

/** The places one lands and searches. box: Blender x0, y0, x1, y1; indoor: number of the building in indoor.bin (navbuild.ts BOXES). */
export interface Spot { name: string; box: [number, number, number, number]; indoor?: number; loot: keyof typeof LOOT; n: number; pull: number }
export const SPOTS: Spot[] = [
  { name: '教学楼', box: [8, 78, 125, 119], indoor: 0, loot: 'common', n: 78, pull: 6 },
  { name: '餐厅', box: [-168, 50, -106, 104], indoor: 1, loot: 'food', n: 30, pull: 3 },
  { name: '体育馆', box: [-4, 214, 66, 275], indoor: 2, loot: 'gym', n: 30, pull: 3.4 },
  { name: '学生公寓', box: [-165, -2, -40, 24], indoor: 3, loot: 'common', n: 44, pull: 3 },
  { name: '操场', box: [-95, 70, 0, 180], loot: 'common', n: 26, pull: 1.2 },
  { name: '五彩广场', box: [20, 25, 78, 74], loot: 'common', n: 20, pull: 1.6 },
  { name: '园子', box: [22, 160, 84, 206], loot: 'common', n: 16, pull: 1.3 },
  { name: '篮球场', box: [-140, 86, -98, 160], loot: 'common', n: 12, pull: 1.2 },
  { name: '羽毛球场', box: [-140, 170, -105, 206], loot: 'common', n: 8, pull: 0.8 },
  { name: '校门', box: [-30, 5, 20, 40], loot: 'common', n: 13, pull: 1 },
  { name: '图书馆', box: [101, 28, 133, 68], indoor: 4, loot: 'common', n: 44, pull: 3 },
  { name: '科技馆', box: [50, -2, 119, 16], indoor: 5, loot: 'common', n: 48, pull: 3 },
  { name: '图书馆前', box: [76, 20, 101, 82], loot: 'common', n: 10, pull: 0.7 },
  { name: '南门', box: [-60, 205, 0, 252], loot: 'common', n: 13, pull: 0.9 },
];

/** 缩圈: from `at` on the circle is announced (white), from `move` to `end` it closes in on it. dps: outside, per second. */
export const ZONE = {
  first: 200,                                      // everything is inside at the start
  steps: [
    { at: 60, move: 190, end: 265, r: 95, dps: 0.6, call: '上课铃响了，年级主任开始巡查' },
    { at: 290, move: 375, end: 430, r: 55, dps: 1.2, call: '第二节课，巡查范围缩小' },
    { at: 450, move: 515, end: 560, r: 28, dps: 2.4, call: '第三节课，巡查范围缩小' },
    { at: 575, move: 620, end: 655, r: 11, dps: 5, call: '预备铃响了，最后一圈' },
    { at: 668, move: 692, end: 725, r: 0.5, dps: 9, call: '放学铃响了，决胜时刻' },
  ],
  drops: [215, 390, 540],                               // 加餐箱
  /** Where the last circle may lie: open ground (Blender x, y, how far around). */
  finals: [[-47, 125, 28], [49, 50, 16], [52, 184, 14], [-118, 122, 12], [48, 126, 10], [-10, 26, 12], [90, 52, 9]] as [number, number, number][],
};

/** How many should be left at which time (s). When there are more than that, the others notice each other further off, when there are fewer,
 * later (bots.ts heat): so somebody goes out all the time, a duel is decided within seconds, and some are still there for the last circle. */
export const LEFT: [number, number][] = [[60, 20], [120, 19], [190, 17], [265, 14.5], [375, 11.5], [430, 9.8], [515, 7.4], [560, 6], [620, 4.2], [655, 3], [725, 1]];
export function leftAt(t: number) {
  let a = LEFT[0];
  for (const b of LEFT) { if (t < b[0]) return t <= a[0] ? a[1] : a[1] + (b[1] - a[1]) * (t - a[0]) / (b[0] - a[0]); a = b; }
  return a[1];
}
/** What the others' water does to each other (factor). */
export const AMONG = 0.5;

export const RULES = {
  players: 20,
  walk: 4.4, run: 6.9, crouch: 2.3, aimed: 0.55,     // ground speeds (m/s); aimed: factor
  flight: { height: 115, speed: 24 },                // 纸飞机
  dive: 32, glide: 7.5, glideOpen: 32, forward: 13,  // falling, under the umbrella, the height where it opens by itself, steering speed
  // 双排: soaked while the other still stands, one is only 走不动 (bleed: s until out, shorter each time), and is dried off by the other (help: s)
  bleed: 75, help: 6, helpHp: 35, crawl: 0.95, helpReach: 2.1,
  reach: 2.6,                                        // picking up
  energyRegen: 1.1, energyUse: 1.0,                  // while there is 能量: 干爽值 per second, 能量 used per second
};

export type Level = 'easy' | 'normal' | 'hard';
/** The others. react: seconds before the first shot; err: aim error (radians) at first and once settled; see: how far; crowd: how many go for the
 * same person at once; hurt: what their water does to the player (factor). */
export interface Skill { react: [number, number]; err0: number; err1: number; settle: number; see: number; burst: number; crowd: number }
export const LEVELS: Record<Level, Skill & { name: string; hurt: number }> = {
  easy: { name: '轻松', react: [1, 1.9], err0: 0.14, err1: 0.046, settle: 0.7, see: 50, burst: 0.6, crowd: 1, hurt: 0.38 },
  normal: { name: '普通', react: [0.75, 1.5], err0: 0.12, err1: 0.036, settle: 0.95, see: 65, burst: 0.75, crowd: 1, hurt: 0.43 },
  hard: { name: '高手', react: [0.5, 1.05], err0: 0.09, err1: 0.026, settle: 1.2, see: 80, burst: 1, crowd: 2, hurt: 0.5 },
};

/** The others' names (made up; no real classmates). */
export const NAMES = ['晚自习不打烊', '食堂第一名', '数学课代表', '跑操从不缺席', '后排靠窗', '借我抄抄', '三楼打水人', '最后一道大题', '操场小旋风', '今天谁值日',
  '五彩广场常驻', '牛肉面加蛋', '早读困困', '黑板擦', '物理不及格', '体育课请假', '篮球场等你', '放学别走', '图书馆占座王', '作业在家没带', '自行车棚看守', '银杏叶书签',
  '午休睡过头', '二食堂阿姨好', '卷子雪花飘', '广播站点歌', '课间十分钟', '同桌的橡皮', '黄河边吹风', '百合与玫瑰'];
