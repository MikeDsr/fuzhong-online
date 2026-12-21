import { DEFAULT_PROFILE, type Look } from './profile';

/**
 * Accounts: register, log in, play as a guest.
 *
 * There is no server yet. `LocalAccounts` keeps the accounts in this browser (localStorage), so a name is
 * only "taken" on this computer and an account does not follow the player to another device. Everything the
 * game needs goes through the `AccountService` interface: when the server comes, a `RemoteAccounts` with the
 * same methods replaces it (main.ts makes the one instance) and nothing else changes.
 *
 * Planned server API (HTTPS only; the server hashes the password itself, with its own salt):
 *   POST /api/register {name, password, look}  -> {account, token} | 409 name taken
 *   POST /api/login    {name, password}        -> {account, token} | 401
 *   GET  /api/name?n=  -> {taken}
 *   PUT  /api/look     {look} (Authorization: Bearer token)
 *
 * Locally the password is never stored: only a PBKDF2-SHA256 hash with a random salt. In a secure page
 * (https, localhost) the browser's WebCrypto does it; over plain http on the LAN (testing on a phone)
 * WebCrypto is missing and the small SHA-256 below does it, with fewer rounds (each record keeps its own).
 */

export interface Account { id: string; name: string; look: Look; created: number }
export type AuthResult = { ok: true; account: Account } | { ok: false; error: string };

export interface AccountService {
  /** true once accounts live on a server (names unique for everyone, log in anywhere) */
  readonly online: boolean;
  current(): Account | null;
  nameTaken(name: string): Promise<boolean>;
  register(name: string, password: string, look: Look): Promise<AuthResult>;
  login(name: string, password: string): Promise<AuthResult>;
  saveLook(look: Look): Promise<void>;
  logout(): void;
}

// ---- rules shared by the form and the service (the server will check the same)
export const NAME_MIN = 2, NAME_MAX = 12, PASS_MIN = 6, PASS_MAX = 32;

export function cleanName(s: string) { return s.normalize('NFKC').trim(); }

/** '' when the user name is acceptable, else why not. */
export function checkName(raw: string) {
  const n = cleanName(raw);
  if (n.length < NAME_MIN) return `用户名至少 ${NAME_MIN} 个字`;
  if (n.length > NAME_MAX) return `用户名最多 ${NAME_MAX} 个字`;
  if (!/^[\p{Script=Han}A-Za-z0-9_\-·]+$/u.test(n)) return '用户名只能用汉字、字母、数字和 _ - ·';
  return '';
}

/** '' when the password is acceptable, else why not. */
export function checkPassword(p: string) {
  if (p.length < PASS_MIN) return `密码至少 ${PASS_MIN} 位`;
  if (p.length > PASS_MAX) return `密码最多 ${PASS_MAX} 位`;
  if (/^\s|\s$/.test(p)) return '密码首尾不能是空格';
  return '';
}

const key = (name: string) => cleanName(name).toLowerCase();   // names are unique ignoring case

// ---------------------------------------------------------------- this browser
interface Rec { id: string; name: string; salt: string; hash: string; iter: number; algo: 'pbkdf2-sha256'; look: Look; created: number }

const ACC = 'fz-accounts-v1', SES = 'fz-session-v1';

export class LocalAccounts implements AccountService {
  readonly online = false;
  private me: Account | null = null;

  constructor() {
    const id = read<{ id?: string }>(SES)?.id;
    const r = id ? Object.values(this.all()).find((x) => x.id === id) : undefined;
    this.me = r ? toAccount(r) : null;
  }

  current() { return this.me; }

  async nameTaken(name: string) { return key(name) in this.all(); }

  async register(name: string, password: string, look: Look): Promise<AuthResult> {
    const why = checkName(name) || checkPassword(password);
    if (why) return { ok: false, error: why };
    const all = this.all();
    if (key(name) in all) return { ok: false, error: '这个用户名已经有人用了，换一个吧' };
    const salt = randomHex(16);
    const iter = crypto.subtle ? 150000 : 20000;
    const r: Rec = { id: randomHex(12), name: cleanName(name), salt, iter, algo: 'pbkdf2-sha256',
      hash: await pbkdf2(password, salt, iter), look: { ...look }, created: Date.now() };
    all[key(name)] = r;
    if (!write(ACC, all)) return { ok: false, error: '浏览器不让保存（可能是无痕模式），没法注册' };
    return this.enter(r);
  }

  async login(name: string, password: string): Promise<AuthResult> {
    const r = this.all()[key(name)];
    // the same answer for an unknown name and a wrong password
    if (!r || (await pbkdf2(password, r.salt, r.iter)) !== r.hash) return { ok: false, error: '用户名或密码不对' };
    return this.enter(r);
  }

  async saveLook(look: Look) {
    if (!this.me) return;
    const all = this.all();
    const r = all[key(this.me.name)];
    if (!r) return;
    r.look = { ...look };
    this.me.look = { ...look };
    write(ACC, all);
  }

  logout() {
    this.me = null;
    try { localStorage.removeItem(SES); } catch { /* nothing kept */ }
  }

  private enter(r: Rec): AuthResult {
    this.me = toAccount(r);
    write(SES, { id: r.id });
    return { ok: true, account: this.me };
  }

  private all(): Record<string, Rec> { return read<Record<string, Rec>>(ACC) ?? {}; }
}

function toAccount(r: Rec): Account {
  const d = DEFAULT_PROFILE.look;
  return { id: r.id, name: r.name, created: r.created, look: { ...d, ...(r.look ?? {}) } };
}

function read<T>(k: string): T | null {
  try { const s = localStorage.getItem(k); return s ? JSON.parse(s) as T : null; } catch { return null; }
}

function write(k: string, v: unknown) {
  try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch { return false; }
}

function randomHex(n: number) {
  const b = new Uint8Array(n);
  crypto.getRandomValues(b);
  return hex(b);
}

const hex = (b: Uint8Array) => Array.from(b, (x) => x.toString(16).padStart(2, '0')).join('');

// ---------------------------------------------------------------- PBKDF2-SHA256 (32-byte key, hex)
async function pbkdf2(password: string, saltHex: string, iter: number): Promise<string> {
  const pw = new TextEncoder().encode(password);
  const salt = new Uint8Array(saltHex.match(/../g)!.map((h) => parseInt(h, 16)));
  if (crypto.subtle) {
    const k = await crypto.subtle.importKey('raw', pw, 'PBKDF2', false, ['deriveBits']);
    const bits = await crypto.subtle.deriveBits({ name: 'PBKDF2', hash: 'SHA-256', salt, iterations: iter }, k, 256);
    return hex(new Uint8Array(bits));
  }
  return hex(pbkdf2Js(pw, salt, iter));
}

// plain-http fallback: SHA-256 (FIPS 180-4), HMAC, PBKDF2 with one 32-byte block
const K = new Uint32Array([
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2]);

function sha256(msg: Uint8Array): Uint8Array {
  const l = msg.length, nb = ((l + 9 + 63) >> 6) << 6;
  const m = new Uint8Array(nb);
  m.set(msg);
  m[l] = 0x80;
  const dv = new DataView(m.buffer);
  dv.setUint32(nb - 4, (l * 8) >>> 0);
  dv.setUint32(nb - 8, Math.floor(l / 0x20000000));
  const h = new Uint32Array([0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19]);
  const w = new Uint32Array(64);
  const r = (x: number, n: number) => (x >>> n) | (x << (32 - n));
  for (let o = 0; o < nb; o += 64) {
    for (let i = 0; i < 16; i++) w[i] = dv.getUint32(o + i * 4);
    for (let i = 16; i < 64; i++) {
      const s0 = r(w[i - 15], 7) ^ r(w[i - 15], 18) ^ (w[i - 15] >>> 3);
      const s1 = r(w[i - 2], 17) ^ r(w[i - 2], 19) ^ (w[i - 2] >>> 10);
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
    }
    let [a, b, c, d, e, f, g, hh] = h;
    for (let i = 0; i < 64; i++) {
      const t1 = (hh + (r(e, 6) ^ r(e, 11) ^ r(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + w[i]) >>> 0;
      const t2 = ((r(a, 2) ^ r(a, 13) ^ r(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) >>> 0;
      hh = g; g = f; f = e; e = (d + t1) >>> 0; d = c; c = b; b = a; a = (t1 + t2) >>> 0;
    }
    h[0] += a; h[1] += b; h[2] += c; h[3] += d; h[4] += e; h[5] += f; h[6] += g; h[7] += hh;
  }
  const out = new Uint8Array(32);
  const ov = new DataView(out.buffer);
  for (let i = 0; i < 8; i++) ov.setUint32(i * 4, h[i]);
  return out;
}

function hmacFactory(key: Uint8Array) {
  const k = new Uint8Array(64);
  k.set(key.length > 64 ? sha256(key) : key);
  const ip = k.map((x) => x ^ 0x36), op = k.map((x) => x ^ 0x5c);
  return (msg: Uint8Array) => {
    const a = new Uint8Array(64 + msg.length); a.set(ip); a.set(msg, 64);
    const b = new Uint8Array(96); b.set(op); b.set(sha256(a), 64);
    return sha256(b);
  };
}

function pbkdf2Js(pw: Uint8Array, salt: Uint8Array, iter: number): Uint8Array {
  const prf = hmacFactory(pw);
  const s = new Uint8Array(salt.length + 4); s.set(salt); s[s.length - 1] = 1;
  let u = prf(s);
  const t = u.slice();
  for (let i = 1; i < iter; i++) { u = prf(u); for (let j = 0; j < 32; j++) t[j] ^= u[j]; }
  return t;
}

/** Test hook: both PBKDF2 paths must agree (used by the dev check, not by the game). */
export async function _selfTest() {
  const salt = '00112233445566778899aabbccddeeff';
  const a = crypto.subtle ? await pbkdf2('附中 test', salt, 1000) : '';
  const b = hex(pbkdf2Js(new TextEncoder().encode('附中 test'), new Uint8Array(salt.match(/../g)!.map((h) => parseInt(h, 16))), 1000));
  return { subtle: a, js: b, same: !a || a === b };
}
