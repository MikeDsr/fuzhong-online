"""Screenshots of the web game from the fixed viewpoints in tools/views.json, for before/after checks.

    python3 tools/views.py OUT_DIR [view ...]          (all views when none are named)
    python3 tools/views.py --diff DIR_A DIR_B           (compare two runs: changed pixels per view)
    VIEWS_Q='&q=low' python3 tools/views.py OUT_DIR     (a quality tier: high / mid / low, src/tier.ts)

Runs the Vite dev server of this folder on port 5199 and a headless Chrome (software WebGL, so it works
without a GPU). Grass wind is frozen so two runs of the same scene give the same pictures.
Needs: pip install playwright pillow numpy; a Chrome at /usr/bin/google-chrome (or set CHROME).
"""
import json, math, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.dirname(HERE)


def shoot(out, names):
    from playwright.sync_api import sync_playwright
    views = json.load(open(os.path.join(HERE, 'views.json')))['views']
    names = names or list(views)
    os.makedirs(out, exist_ok=True)
    srv = subprocess.Popen(['npx', 'vite', '--port', '5199', '--strictPort'], cwd=WEB,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(4)
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=os.environ.get('CHROME', '/usr/bin/google-chrome'),
                                   args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader',
                                         '--ignore-gpu-blocklist'])
            pg = b.new_page(viewport={'width': 1280, 'height': 720})
            pg.on('console', lambda m: m.type == 'error' and print('console:', m.text[:200]))
            t0 = time.time()
            # no NPCs: the same picture every run; VIEWS_Q adds to the address, e.g. VIEWS_Q='&q=low' (quality tier)
            pg.goto('http://localhost:5199/?npc=0' + os.environ.get('VIEWS_Q', ''), timeout=120000)
            pg.wait_for_function('() => !document.getElementById("start").classList.contains("hidden")',
                                 timeout=900000)
            print(f'loaded in {time.time() - t0:.0f} s')
            pg.evaluate('''async () => {
                document.getElementById("start").classList.add("hidden");
                window.__THREE = await import('/node_modules/.vite/deps/three.js');
                const g = window.__game.grass();
                if (g) { const u = g.update.bind(g); g.update = (t, c, p) => u(0, c, p); }   // freeze the wind
            }''')
            for n in names:
                x, y, yaw, pitch, top = views[n]
                pg.evaluate(f'''() => {{
                    const g = window.__game, THREE = window.__THREE;
                    const rc = new THREE.Raycaster(new THREE.Vector3({x}, {top}, {-y}), new THREE.Vector3(0, -1, 0));
                    const hs = rc.intersectObjects(g.world.scene.children, true)
                        .filter(h => h.object.visible && h.object.material && h.object.material.type !== 'ShaderMaterial');
                    g.player.pos.set({x}, (hs.length ? hs[0].point.y : 0) + 0.05, {-y}); g.player.vel.set(0, 0, 0);
                    g.player.yaw = g.player.facing = {math.radians(yaw)}; g.player.pitch = {math.radians(pitch)};
                    g.player.firstPerson = false; }}''')
                pg.wait_for_timeout(2500)
                pg.screenshot(path=os.path.join(out, n + '.png'))
                print('shot', n, flush=True)
            b.close()
    finally:
        srv.terminate()


def diff(a, b):
    import numpy as np
    from PIL import Image
    worst = 0
    for f in sorted(os.listdir(a)):
        if not f.endswith('.png') or f.startswith('diff_') or not os.path.exists(os.path.join(b, f)):
            continue
        x = np.asarray(Image.open(os.path.join(a, f)).convert('RGB')).astype(np.int16)
        y = np.asarray(Image.open(os.path.join(b, f)).convert('RGB')).astype(np.int16)
        d = np.abs(x - y).max(axis=2)
        changed = float((d > 8).mean() * 100)
        worst = max(worst, changed)
        print(f'{f[:-4]:12s} changed pixels {changed:6.3f} %   max difference {int(d.max())}')
        if changed > 0.01:
            m = Image.fromarray(np.where(d > 8, 255, 0).astype('uint8'))
            side = Image.new('RGB', (x.shape[1] * 3, x.shape[0]))
            side.paste(Image.open(os.path.join(a, f)).convert('RGB'), (0, 0))
            side.paste(Image.open(os.path.join(b, f)).convert('RGB'), (x.shape[1], 0))
            side.paste(m.convert('RGB'), (x.shape[1] * 2, 0))
            side.save(os.path.join(b, 'diff_' + f[:-4] + '.jpg'), quality=80)
    print(f'worst view: {worst:.3f} % of pixels changed')


if __name__ == '__main__':
    if sys.argv[1] == '--diff':
        diff(sys.argv[2], sys.argv[3])
    else:
        shoot(sys.argv[1], sys.argv[2:])
