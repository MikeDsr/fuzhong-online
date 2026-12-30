import * as THREE from 'three';
import { hurried, pause, settle } from './pace';

/**
 * 中 / 低 (src/tier.ts): the big opaque textures (baked atlases, light maps, ground and picture textures) are
 * compressed on the graphics card itself right after they are uploaded: BC7 on computers, ASTC 4x4 on phones and
 * Apple chips, 1 byte per texel instead of 4. The same resolution, a quarter of the memory (中 2.1 GB -> 0.5 GB:
 * browsers on phones close pages that take more than about 1 GB), and every texture read costs a quarter of the
 * memory traffic, which is what integrated and phone GPUs are short of. The files stay small WebP; nothing extra is
 * downloaded and a new bake needs no extra step. A device with neither format keeps the plain textures.
 *
 * One fragment = one 4x4 block: the line through the block's colours (principal axis, refined once by least squares),
 * its two ends and 16 (BC7 mode 6) or 8 (ASTC, 8-bit ends) steps between them. Mip levels: those the card made.
 * tools/texpack.html measures the loss (PSNR) on the game's own textures.
 */
const HEAD = /* glsl */ `#version 300 es
precision highp float;
precision highp int;
precision highp sampler2D;
precision highp usampler2D;
uniform sampler2D src;
uniform int lod;
uniform ivec2 size;
out uvec4 block;
vec3 px[16];
vec3 toS(vec3 c) { return mix(1.055 * pow(max(c, vec3(1e-6)), vec3(1.0 / 2.4)) - 0.055, c * 12.92, vec3(lessThanEqual(c, vec3(0.0031308)))); }
uint o[4];
void put(int at, int n, uint v) {
  int w = at >> 5, s = at & 31;
  o[w] |= v << s;
  if (s + n > 32) o[w + 1] |= v >> (32 - s);
}
// the ends (0..1) of the line that fits the block's colours
void fit(int steps, out vec3 a, out vec3 b) {
  vec3 mean = vec3(0.0), lo = vec3(1.0), hi = vec3(0.0);
  for (int i = 0; i < 16; i++) { mean += px[i]; lo = min(lo, px[i]); hi = max(hi, px[i]); }
  mean /= 16.0;
  float xx = 0.0, xy = 0.0, xz = 0.0, yy = 0.0, yz = 0.0, zz = 0.0;
  for (int i = 0; i < 16; i++) { vec3 d = px[i] - mean; xx += d.x * d.x; xy += d.x * d.y; xz += d.x * d.z; yy += d.y * d.y; yz += d.y * d.z; zz += d.z * d.z; }
  mat3 C = mat3(xx, xy, xz, xy, yy, yz, xz, yz, zz);
  vec3 ax = xx >= yy && xx >= zz ? C[0] : yy >= zz ? C[1] : C[2];
  for (int i = 0; i < 5; i++) { float m = max(max(abs(ax.x), abs(ax.y)), abs(ax.z)); if (m < 1e-12) break; ax = C * (ax / m); }
  float l = length(ax);
  if (l < 1e-9) { a = b = mean; return; }
  ax /= l;
  float t0 = 1e9, t1 = -1e9;
  for (int i = 0; i < 16; i++) { float t = dot(px[i] - mean, ax); t0 = min(t0, t); t1 = max(t1, t); }
  a = clamp(mean + ax * t0, 0.0, 1.0); b = clamp(mean + ax * t1, 0.0, 1.0);
  // with the steps chosen, the best ends for them
  vec3 d = b - a; float dd = dot(d, d), n = float(steps);
  if (dd < 1e-9) return;
  float aa = 0.0, ab = 0.0, bb = 0.0; vec3 pa = vec3(0.0), pb = vec3(0.0);
  for (int i = 0; i < 16; i++) {
    float w = floor(clamp(dot(px[i] - a, d) / dd, 0.0, 1.0) * n + 0.5) / n, v = 1.0 - w;
    aa += v * v; ab += v * w; bb += w * w; pa += v * px[i]; pb += w * px[i];
  }
  float det = aa * bb - ab * ab;
  if (det < 1e-6) return;
  a = clamp((pa * bb - pb * ab) / det, 0.0, 1.0); b = clamp((pb * aa - pa * ab) / det, 0.0, 1.0);
}
void load() {
  ivec2 p = ivec2(gl_FragCoord.xy) * 4;
  for (int i = 0; i < 16; i++) px[i] = toS(texelFetch(src, min(p + ivec2(i & 3, i >> 2), size - 1), lod).rgb);
  o[0] = o[1] = o[2] = o[3] = 0u;
}
`;
const BC7 = HEAD + /* glsl */ `
// 7 bits and a shared lowest bit per end: the lowest bit that comes nearer
uvec4 end7(vec3 v, out vec3 r) {
  vec3 c = v * 255.0;
  vec3 q0 = clamp(floor(c * 0.5 + 0.5), 0.0, 127.0), q1 = clamp(floor((c - 1.0) * 0.5 + 0.5), 0.0, 127.0);
  vec3 r0 = q0 * 2.0, r1 = q1 * 2.0 + 1.0;
  bool one = dot(r1 - c, r1 - c) <= dot(r0 - c, r0 - c);
  r = (one ? r1 : r0) / 255.0;
  return uvec4(one ? q1 : q0, one ? 1.0 : 0.0);
}
void main() {
  load();
  vec3 a, b, ra, rb;
  fit(15, a, b);
  uvec4 ea = end7(a, ra), eb = end7(b, rb);
  vec3 d = rb - ra; float dd = max(dot(d, d), 1e-9);
  uint w[16];
  for (int i = 0; i < 16; i++) w[i] = uint(clamp(dot(px[i] - ra, d) / dd, 0.0, 1.0) * 15.0 + 0.5);
  if (w[0] > 7u) { uvec4 t = ea; ea = eb; eb = t; for (int i = 0; i < 16; i++) w[i] = 15u - w[i]; }   // the first index has 3 bits
  put(0, 7, 64u);
  put(7, 7, ea.r); put(14, 7, eb.r); put(21, 7, ea.g); put(28, 7, eb.g); put(35, 7, ea.b); put(42, 7, eb.b);
  put(49, 7, 127u); put(56, 7, 127u); put(63, 1, ea.a); put(64, 1, eb.a);
  put(65, 3, w[0]);
  for (int i = 1; i < 16; i++) put(64 + i * 4, 4, w[i]);
  block = uvec4(o[0], o[1], o[2], o[3]);
}`;
const ASTC = HEAD + /* glsl */ `
void main() {
  load();
  vec3 a, b;
  fit(7, a, b);
  uvec3 ea = uvec3(a * 255.0 + 0.5), eb = uvec3(b * 255.0 + 0.5);
  if (ea.r + ea.g + ea.b > eb.r + eb.g + eb.b) { uvec3 t = ea; ea = eb; eb = t; }          // (the other order means something else)
  vec3 ra = vec3(ea) / 255.0, d = vec3(eb) / 255.0 - ra; float dd = max(dot(d, d), 1e-9);
  put(0, 11, 0x53u);                       // 4x4 weights of 3 bits; one partition; ends: RGB, 8 bits each
  put(13, 4, 8u);
  put(17, 8, ea.r); put(25, 8, eb.r); put(33, 8, ea.g); put(41, 8, eb.g); put(49, 8, ea.b); put(57, 8, eb.b);
  for (int i = 0; i < 16; i++) {           // the weights run backwards from the block's last bit
    uint w = uint(clamp(dot(px[i] - ra, d) / dd, 0.0, 1.0) * 7.0 + 0.5);
    int at = 127 - i * 3;
    put(at, 1, w & 1u); put(at - 1, 1, (w >> 1) & 1u); put(at - 2, 1, w >> 2);
  }
  block = uvec4(o[0], o[1], o[2], o[3]);
}`;
const VERT = `#version 300 es
void main() { gl_Position = vec4(gl_VertexID == 1 ? 3.0 : -1.0, gl_VertexID == 2 ? 3.0 : -1.0, 0.0, 1.0); }`;

export type PackKind = 'bc7' | 'astc';

export class TexPacker {
  readonly kind: PackKind | null = null;
  private gl: WebGL2RenderingContext;
  private prog: WebGLProgram | null = null;
  private u: Record<string, WebGLUniformLocation | null> = {};
  private made = new Map<THREE.Texture, THREE.CompressedTexture>();
  /** Megabytes of graphics memory before and after (for ?perf=1 and the tests). */
  readonly stats = { n: 0, before: 0, after: 0 };

  constructor(private renderer: THREE.WebGLRenderer, force?: PackKind) {
    const gl = this.gl = renderer.getContext() as WebGL2RenderingContext;
    const astc = !!gl.getExtension('WEBGL_compressed_texture_astc'), bc7 = !!gl.getExtension('EXT_texture_compression_bptc');
    const kind = force ?? (bc7 ? 'bc7' : 'astc');
    if (!(kind === 'bc7' ? bc7 : astc)) return;
    const sh = (type: number, text: string) => { const s = gl.createShader(type)!; gl.shaderSource(s, text); gl.compileShader(s); return s; };
    const p = gl.createProgram()!, v = sh(gl.VERTEX_SHADER, VERT), f = sh(gl.FRAGMENT_SHADER, kind === 'bc7' ? BC7 : ASTC);
    gl.attachShader(p, v); gl.attachShader(p, f);
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) { console.warn('texpack:', gl.getShaderInfoLog(f) || gl.getProgramInfoLog(p)); return; }
    gl.deleteShader(v); gl.deleteShader(f);
    this.prog = p;
    for (const k of ['src', 'lod', 'size']) this.u[k] = gl.getUniformLocation(p, k);
    this.kind = kind;
  }

  /** Worth it and possible: large, whole blocks, colours. (Materials that use the alpha are left out by packAll.) */
  private takes(t: THREE.Texture | null): t is THREE.Texture {
    if (!t || (t as THREE.CompressedTexture).isCompressedTexture || (t as any).isRenderTargetTexture || t.flipY) return false;
    const i = t.image as { width: number; height: number } | null;
    return !!i && i.width * i.height >= 512 * 512 && i.width % 4 === 0 && i.height % 4 === 0 && t.colorSpace === THREE.SRGBColorSpace && t.generateMipmaps;
  }

  /** The textures under root to the graphics card, compressed where it pays, one at a time with pauses. */
  async packAll(root: THREE.Object3D, onDone: (f: number) => void = () => {}) {
    const users = new Map<THREE.Texture, { m: any; k: string }[]>(), alpha = new Set<THREE.Texture>();
    const mats = new Set<THREE.Material>();
    root.traverse((o) => { for (const m of ([] as THREE.Material[]).concat((o as THREE.Mesh).material ?? [])) mats.add(m); });
    for (const m of mats as Set<any>) for (const k of ['map', 'lightMap']) {
      const t = m[k] as THREE.Texture | null;
      if (!t?.isTexture) continue;
      if (!users.has(t)) users.set(t, []);
      users.get(t)!.push({ m, k });
      if (m.transparent || m.alphaTest > 0) alpha.add(t);
    }
    const area = (t: THREE.Texture) => { const i = t.image as { width?: number; height?: number } | null; return (i?.width ?? 0) * (i?.height ?? 0) + 4e5; };
    let all = 0, done = 0;
    for (const t of users.keys()) all += area(t);
    for (const [t, us] of users) {
      onDone(done / all);
      done += area(t);
      if (!this.kind || alpha.has(t) || !this.takes(t)) continue;
      const c = this.made.get(t) ?? await this.pack(t).catch((e) => { console.warn('texpack:', e); return null; });
      if (!c) continue;
      this.made.set(t, c);
      for (const { m, k } of us) m[k] = c;
    }
  }

  private async pack(t: THREE.Texture): Promise<THREE.CompressedTexture> {
    const { gl, renderer } = this, { width: W, height: H } = t.image as { width: number; height: number };
    await sendTexture(renderer, t);                           // (and its mip levels)
    const src = (renderer.properties.get(t) as { __webglTexture: WebGLTexture }).__webglTexture;
    const levels = Math.floor(Math.log2(Math.max(W, H))) + 1;
    // the new texture, empty; the blocks go into it from one buffer on the card to the other (they used to come back to the page and
    // go out again: 16 MB for a 4K picture, and rubbish to collect)
    const mips = Array.from({ length: levels }, (_, l) => ({ data: null, width: Math.max(1, W >> l), height: Math.max(1, H >> l) }));
    const c = new THREE.CompressedTexture(mips as any, W, H, (this.kind === 'bc7' ? THREE.RGBA_BPTC_Format : THREE.RGBA_ASTC_4x4_Format) as any);
    c.name = t.name;
    c.colorSpace = t.colorSpace;
    c.wrapS = t.wrapS; c.wrapT = t.wrapT;
    c.magFilter = t.magFilter; c.minFilter = t.minFilter;
    c.anisotropy = t.anisotropy;
    c.channel = t.channel;
    c.offset.copy(t.offset); c.repeat.copy(t.repeat); c.center.copy(t.center); c.rotation = t.rotation;
    c.needsUpdate = true;
    c.source.dataReady = false;
    renderer.initTexture(c);
    c.source.dataReady = true;
    const packed = (renderer.properties.get(c) as { __webglTexture: WebGLTexture }).__webglTexture;
    const fmt = this.kind === 'bc7' ? 0x8E8D : 0x93D0;            // (sRGB: takes() lets nothing else through)
    const target = gl.createTexture()!, fb = gl.createFramebuffer()!, bw = Math.ceil(W / 4), bh = Math.ceil(H / 4);
    gl.bindTexture(gl.TEXTURE_2D, target);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA32UI, bw, bh);
    gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, target, 0);
    renderer.resetState();
    for (let l = 0; l < levels; l++) {
      const w = Math.max(1, W >> l), h = Math.max(1, H >> l), cw = Math.ceil(w / 4), ch = Math.ceil(h / 4);
      const strips = Math.max(1, Math.ceil(cw * ch / 300000));   // (in pieces: the opening's pictures share the card)
      for (let s = 0; s < strips; s++) {
        const y0 = Math.floor(ch * s / strips), y1 = Math.floor(ch * (s + 1) / strips), n = cw * (y1 - y0) * 16;
        gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
        gl.useProgram(this.prog);
        gl.bindVertexArray(null);
        gl.activeTexture(gl.TEXTURE0);
        gl.bindTexture(gl.TEXTURE_2D, src);
        gl.bindSampler(0, null);
        gl.uniform1i(this.u.src, 0); gl.uniform1i(this.u.lod, l); gl.uniform2i(this.u.size, w, h);
        gl.viewport(0, 0, cw, ch);
        gl.enable(gl.SCISSOR_TEST); gl.scissor(0, y0, cw, y1 - y0);
        for (const c of [gl.DEPTH_TEST, gl.BLEND, gl.CULL_FACE, gl.STENCIL_TEST, gl.SAMPLE_ALPHA_TO_COVERAGE]) gl.disable(c);
        gl.colorMask(true, true, true, true);
        gl.drawArrays(gl.TRIANGLES, 0, 3);
        // read back without making the page wait for the card
        const pbo = gl.createBuffer()!;
        gl.bindBuffer(gl.PIXEL_PACK_BUFFER, pbo);
        gl.bufferData(gl.PIXEL_PACK_BUFFER, n, gl.STREAM_COPY);
        gl.pixelStorei(gl.PACK_ALIGNMENT, 4);
        gl.readPixels(0, y0, cw, y1 - y0, gl.RGBA_INTEGER, gl.UNSIGNED_INT, 0);
        gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null);
        gl.disable(gl.SCISSOR_TEST);
        if (hurried()) { renderer.resetState(); if (n > 4096) await settle(gl); }
        else {
          const done = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0)!;
          gl.flush();
          renderer.resetState();
          if (n > 4096) for (let i = 0; i < 2000; i++) {
            await (i ? new Promise((r) => setTimeout(r, 1)) : pause());
            const st = gl.clientWaitSync(done, 0, 0);
            if (st === gl.ALREADY_SIGNALED || st === gl.CONDITION_SATISFIED) break;
            if (st === gl.WAIT_FAILED) break;
          }
          gl.deleteSync(done);
        }
        renderer.state.activeTexture(gl.TEXTURE0);
        renderer.state.bindTexture(gl.TEXTURE_2D, packed);
        gl.bindBuffer(gl.PIXEL_UNPACK_BUFFER, pbo);
        gl.pixelStorei(gl.UNPACK_ALIGNMENT, 4);
        gl.compressedTexSubImage2D(gl.TEXTURE_2D, l, 0, y0 * 4, w, Math.min(h, y1 * 4) - y0 * 4, fmt, n, 0);
        gl.bindBuffer(gl.PIXEL_UNPACK_BUFFER, null);
        renderer.state.unbindTexture();
        gl.deleteBuffer(pbo);
      }
    }
    gl.deleteFramebuffer(fb);
    gl.deleteTexture(target);
    renderer.resetState();
    c.mipmaps = [];                                           // (on the card now)
    this.stats.n++;
    this.stats.before += W * H * 4 * 1.333 / 1048576; this.stats.after += W * H * 1.333 / 1048576;
    t.dispose();
    freeImage(t);
    return c;
  }
}

/** Is it on the graphics card already (packed or sent before)? */
export const onCard = (renderer: THREE.WebGLRenderer, t: THREE.Texture) => !!(renderer.properties.get(t) as { __webglTexture?: WebGLTexture }).__webglTexture;

/**
 * A texture to the card, a strip of rows at a time (a 4K picture in one go held the page for up to 0.1 s: a hitch if the game is
 * already on). The same calls three.js makes, so the same picture; what is no plain picture goes the ordinary way.
 */
export async function sendTexture(renderer: THREE.WebGLRenderer, t: THREE.Texture) {
  const im = t.image as ImageBitmap, props = renderer.properties, gl = renderer.getContext() as WebGL2RenderingContext;
  const plain = typeof ImageBitmap === 'function' && im instanceof ImageBitmap && im.height >= 1024 && t.format === THREE.RGBAFormat &&
    t.type === THREE.UnsignedByteType && !t.mipmaps?.length && !t.flipY && !t.premultiplyAlpha && t.version > 0 &&
    !(props.get(t) as { __webglTexture?: WebGLTexture }).__webglTexture;
  if (!plain) { renderer.initTexture(t); await pause(); return; }
  t.source.dataReady = false;                               // (three makes the texture, without the picture)
  renderer.initTexture(t);
  t.source.dataReady = true;
  const tex = (props.get(t) as { __webglTexture: WebGLTexture }).__webglTexture, W = im.width, H = im.height, ROWS = 256;
  for (let y = 0; y < H; y += ROWS) {
    await pause();
    renderer.state.activeTexture(gl.TEXTURE0);
    renderer.state.bindTexture(gl.TEXTURE_2D, tex);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 4);
    gl.pixelStorei(gl.UNPACK_SKIP_ROWS, y);
    gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, y, W, Math.min(ROWS, H - y), gl.RGBA, gl.UNSIGNED_BYTE, im);
    gl.pixelStorei(gl.UNPACK_SKIP_ROWS, 0);
  }
  if (t.generateMipmaps) gl.generateMipmap(gl.TEXTURE_2D);
  renderer.state.unbindTexture();
  await pause();
}

/** A decoded picture that is on the graphics card is not needed in memory any more. */
export function freeImage(t: THREE.Texture) {
  const i = t.image as unknown;
  if (typeof ImageBitmap === 'function' && i instanceof ImageBitmap) i.close();
}
