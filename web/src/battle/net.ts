import type { Level } from './data';
import type { Mode } from './record';

/**
 * Playing 和平附中 with other people: what the lobby will ask a server for. There is none yet (owner 2026-12-26: rooms, matching, inviting who is
 * online come with it), so the lobby gets NoServer, shows these ways as 暂未开放 and offers only what can be played alone.
 *
 * To put a server in: write a class with these methods (WebSocket) and hand it to the lobby in battle.ts instead of NoServer. The match itself
 * is ready to run there: sim.ts and bots.ts draw nothing and know no page; everybody is a Fighter (bot: false for people), teams are Sim's
 * `size`, everything that happens goes out through `emit`, and empty places are filled with bots.
 */
export interface Friend { id: string; name: string; state: 'online' | 'lobby' | 'playing' }
export interface RoomPlayer { id: string; name: string; team: number; ready: boolean; host: boolean }
export interface Room { code: string; mode: Mode; level: Level; players: RoomPlayer[]; max: number }
export type NetEvent = { t: 'room'; room: Room | null } | { t: 'invited'; by: Friend; code: string } | { t: 'found'; code: string } | { t: 'waiting'; seconds: number; players: number } | { t: 'lost'; why: string };

export interface OnlineService {
  readonly online: boolean;
  /** 开房间, and by its number into somebody else's. */
  createRoom(mode: Mode, level: Level): Promise<Room>;
  joinRoom(code: string): Promise<Room>;
  leaveRoom(): Promise<void>;
  /** 匹配: with whoever else is looking now; 'found' comes through on(). */
  match(mode: Mode): Promise<void>;
  cancelMatch(): Promise<void>;
  /** Who is online now, and asking one of them along. */
  friends(): Promise<Friend[]>;
  invite(id: string): Promise<void>;
  on(f: (e: NetEvent) => void): () => void;
}

const no = async (): Promise<never> => { throw new Error('服务器还没上线'); };
export class NoServer implements OnlineService {
  readonly online = false;
  createRoom = no; joinRoom = no; match = no; invite = no;
  async leaveRoom() { /* in none */ }
  async cancelMatch() { /* not looking */ }
  async friends() { return []; }
  on() { return () => {}; }
}
