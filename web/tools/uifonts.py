"""Cuts the four display fonts of the menu down to the characters it uses (src/ui/*.woff2, all SIL Open Font License, from github.com/google/fonts).
A character that is missing falls back to the system's font: after changing a headline add it below and run
    python tools/uifonts.py <folder with the full .ttf files>        (needs: pip install fonttools brotli)
"""
import os, subprocess, sys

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
