import type * as THREE from 'three';
import type { Frame, Input } from './input';
import type { Minimap } from './minimap';
import type { Crowd } from './npc/crowd';
import type { Nav } from './npc/nav';
import type { Player } from './player';
import type { Profile } from './profile';
import type { TierCfg } from './tier';
import type { World } from './world';
import { battleScore, kd, loadBattle } from './battle/record';
import battlePic from './ui/battle.webp';

/**
 * 社团: games other people can add (owner 2026-12-25: 共创, whoever has an idea builds it and is its 社长). A club is a folder of its
 * own under src/ with one file that exports a `Club`; it is listed below and shows up in the menu's 社团 page. Its code is only
 * downloaded when somebody starts it, so a club costs nothing while one just walks about.
 *
 * The game calls update() every frame instead of its own walking; the club moves the player and the camera, and draws what it
 * adds to ctx.scene. leave() must take everything away again: the scene, listeners, sounds, the player's place.
 */
export interface ClubContext {
  scene: THREE.Scene; camera: THREE.PerspectiveCamera; renderer: THREE.WebGLRenderer;
  world: World; player: Player; input: Input; minimap: Minimap; nav: Nav; crowd: Crowd;
  profile: Profile; tier: TierCfg; touch: boolean;
  /** A file of public/ (list it in vite.config.ts `later`: then the browser keeps it, and a new one replaces it). */
  file: (rel: string) => Promise<ArrayBuffer>;
  /** Done once every building's inside is there. */
  insides: Promise<void>;
  /** Works out the drawing programs of something new ahead of time (else the first look at it stutters). */
  shaders: (o: THREE.Object3D) => Promise<void>;
  /** Gives the page time to draw between two pieces of work. */
  breathe: () => Promise<void>;
  /** The keyboard goes here first (true: taken); null: back to normal. */
  keys: (f: ((e: KeyboardEvent, down: boolean) => boolean) | null) => void;
  /** Lets the mouse go, to click on something shown by the club (true), and takes it again. */
  mouse: (free: boolean) => void;
  toast: (t: string) => void;
  /** The player's own photo (a picture's address). */
  photo: () => string;
  /** Opens the game's menu. */
  menu: () => void;
  /** Shows what is seen from p (a photo taken from there): the insides of the buildings, the light in them. */
  see: (p: THREE.Vector3) => void;
  /** One's results have changed: the 佳贤榜 is worked out again. */
  scored: () => void;
}
export interface ClubGame {
  done: boolean;
  /** Where one is: the campus shows what is seen from here. */
  playerPos: THREE.Vector3;
  update(dt: number, f: Frame): void;
  /** The menu is open (true) or closed again. */
  pause(on: boolean): void;
  leave(): void;
  /** Something of the club has to be clicked now: the mouse is not taken. */
  readonly freeMouse?: boolean;
  /** In the middle of a game that has a lobby: the menu offers the way back there. */
  readonly inMatch?: boolean;
  toLobby?(): void;
  /** Nobody plays just now, so work in the background may take its time (pace.ts). 'hidden': a waiting page covers the campus, it need not be drawn. */
  readonly idle?: '' | 'lobby' | 'hidden';
}
export interface Club {
  id: string; name: string;
  head: string;                                  // 社长
  line: string;                                  // on its poster, in a few words
  pic: string;                                   // the poster's picture
  about: string;
  facts: string[];                               // short: 人数, 时长, 地点
  record: () => string;                          // one line of one's own results
  score: () => { best: number; recent: number }; // what they give for 社团分: the best ever (0-210), the last 14 days (0-90)
  start(ctx: ClubContext): Promise<ClubGame>;
}

export const CLUBS: Club[] = [
  {
    id: 'battle', name: '和平附中', head: 'MikeDsr', pic: battlePic,
    line: '纸飞机进校，水枪见真章',
    about: '20 个人从纸飞机上跳进校园，捡水枪、穿防水马甲、躲开年级主任的巡查范围，看谁到放学还是干的。',
    facts: ['单排或双排', '一局约 10 分钟', '全校园，室内也能进'],
    record: () => {
      const { solo: a, duo: b } = loadBattle().sum, n = a.games + b.games;
      return n ? `打了 ${n} 局 · 获胜 ${a.wins + b.wins} 场 · K/D ${kd(a.kills + b.kills, a.outs + b.outs).toFixed(2)}` : '还没有打过';
    },
    score: () => battleScore(),
    start: async (ctx) => (await import('./battle/battle')).startBattle(ctx),
  },
];

/** 社团分 (300): the best record in any one club (210) + what all of them gave in the last two weeks (90). */
export function clubScore(): { best: number; recent: number } {
  const l = CLUBS.map((c) => c.score());
  return { best: Math.max(0, ...l.map((s) => s.best)), recent: Math.min(90, l.reduce((v, s) => v + s.recent, 0)) };
}
