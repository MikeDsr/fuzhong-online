"""Cuts the display fonts down to the characters it uses (src/ui/*.woff2, all SIL Open Font License, from github.com/google/fonts).
A character that is missing falls back to the system's font: after changing a headline add it below and run
    python tools/uifonts.py <folder with the full .ttf files>        (needs: pip install fonttools brotli)
"""
import glob, os, subprocess, sys

NUM = '0123456789.,:/%+-×–·（）()'
ABC = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
FONTS = {
    # brush: the red honour roll, seals
    'brush': ('MaShanZheng-Regular.ttf', NUM + '佳贤榜光荣学生卡虚位以待第一二三四五六七八九十名附中天道酬勤金榜题年月日'),
    # poster: 和平附中, club posters, the lobby
    'poster': ('ZCOOLQingKeHuangYou-Regular.ttf', NUM + ABC + '和平附中开始游戏暂未放创建房间匹配单机局返回校园大厅战绩玩法社团招募长你的点子贴在这里进入纸飞机水枪见真章再来一人双排第名联报名加运动会位以待空着到，等服务器通回换'),
    # pen: what a teacher writes on a paper in red, what classmates write in a yearbook
    'pen': ('LongCang-Regular.ttf', NUM + ABC + '，。阅优良中加油继续努力不错写得好第届附鸿宇班校友级北航在读网站名总分最高近天年月日今'),
    # song: heavy type of test papers and the school paper
    'song': ('NotoSerifSC%5Bwght%5D.ttf', NUM + ABC + '附中答题卡学生证综合素质测评成绩报告单洒金校报同录社团招新佳贤榜欢迎来到十里店南街号当前版本未来规划关于作者游戏介绍角色长设置满分考姓名一二三四五六七八九、文化体育运动会十项全场最注意事项通行密封线登记表。'),
}
src, out = sys.argv[1], os.path.join(os.path.dirname(__file__), '..', 'src', 'ui')
for name, (ttf, text) in FONTS.items():
    f = os.path.join(src, ttf)
    if name == 'song':
        g = os.path.join(src, 'song900.ttf')
        subprocess.run([sys.executable, '-m', 'fontTools.varLib.instancer', f, 'wght=900', '-o', g, '-q'], check=True)
        f = g
    subprocess.run([sys.executable, '-m', 'fontTools.subset', f, '--text=' + ''.join(sorted(set(text + ' '))), '--flavor=woff2', '--layout-features=kern', '--output-file=' + os.path.join(out, name + '.woff2')], check=True)
    print(name, os.path.getsize(os.path.join(out, name + '.woff2')))


def hunt():
    """抓老六 (src/hunt): ZCOOL KuaiLe with every character its texts use; its zero, a square, becomes a narrow ring (made of 〇)."""
    from fontTools.ttLib import TTFont
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    root = os.path.join(out, '..', 'hunt')
    text = ''.join(open(p, encoding='utf8').read() for p in glob.glob(root + '/**/*.ts', recursive=True)) + NUM + '，。！？：；、《》“”… '
    f = TTFont(os.path.join(src, 'ZCOOLKuaiLe-Regular.ttf')); names, glyphs, table = f.getBestCmap(), f.getGlyphSet(), f['glyf']
    zero, ring = names[ord('0')], names[0x3007]
    rec = DecomposingRecordingPen(glyphs); glyphs[ring].draw(rec)
    parts, cur = [], []
    for op in rec.value:
        cur.append(op)
        if op[0] == 'closePath': parts.append(cur); cur = []
    def box(c):
        p = [q for op in c for q in op[1] if q]
        return min(q[0] for q in p), min(q[1] for q in p), max(q[0] for q in p), max(q[1] for q in p)
    parts.sort(key=lambda c: box(c)[0] - box(c)[2])
    z, (a, b) = table[zero], (box(parts[0]), box(parts[1]))
    w, pen = (a[2] - a[0] - b[2] + b[0]) / 2, TTGlyphPen(glyphs)
    for i, c in enumerate(parts[:2]):              # outer and inner line each on their own: the stroke stays even
        q, t = box(c), (z.xMin + i * w, z.yMin + i * w, z.xMax - i * w, z.yMax - i * w)
        sx, sy = (t[2] - t[0]) / (q[2] - q[0]), (t[3] - t[1]) / (q[3] - q[1])
        tp = TransformPen(pen, (sx, 0, 0, sy, t[0] - q[0] * sx, t[1] - q[1] * sy))
        for op, args in c: getattr(tp, op)(*args)
    table[zero] = pen.glyph()
    g = os.path.join(src, 'hunt.ttf'); f.save(g)
    subprocess.run([sys.executable, '-m', 'fontTools.subset', g, '--text=' + ''.join(sorted(set(text))), '--flavor=woff2', '--layout-features=', '--no-hinting', '--output-file=' + os.path.join(out, 'hunt.woff2')], check=True)
    print('hunt', os.path.getsize(os.path.join(out, 'hunt.woff2')))

hunt()
