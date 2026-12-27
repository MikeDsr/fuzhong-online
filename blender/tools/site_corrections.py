"""Owner corrections to the traced site plan (the 2010s drawing differs from the campus today).

  python blender/tools/site_corrections.py      (patches blender/campus/site.json in place; idempotent)

trace_siteplan.py calls apply() too, so a re-trace keeps them. No dependencies.

- 原有教学楼 on the drawing is simply 教学楼 today; other names from the school's map board (NAMES).
- 综合教学楼 (planned on the drawing) was never built: the area is a large garden (园子). The garden
  layout itself is in layout_plaza.py.
- 图书馆 sits further west (+X) than the drawing shows, about in line with the teaching building's west
  end block (x 112.7..121.7), so the lane between it and the 五彩广场 block is wider. The whole
  footprint is moved LIB_DX west, same size and same north-south position (owner). The campus
  boundary next to it is pushed out by the same amount. GUESS: the exact offset.
- The neighbour wall east of the basketball courts stands further east than the drawing's line (owner
  2026-12-22: from the courts it hid half of the 餐厅's front). COURT_CORNER / COURT_BEND below.
"""
import os
import json

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SITE = os.path.join(ROOT, 'blender', 'campus', 'site.json')
LIB_DX = 8.0              # library moved west (+X) by this; centre x ~109 -> ~117 (o4_end is 112.7..121.7)
BND_Y = (20.0, 70.0)      # boundary vertices beside the library (campus y) move with it
# the wall's corner by the 餐厅, on the drawing's line towards the east: from anywhere on the two courts the whole
# front (x -125..-159) is in view past it (GUESS: how far). The wall along the low courts stays as drawn up to
# COURT_BEND, one of its piers just south of the drop (13 bays from the next corner), and turns there.
COURT_CORNER_OLD, COURT_CORNER, COURT_BEND = [-134.59, 91.25], [-154.0, 88.78], [-140.87, 118.56]
NAMES = {'old_teach6': '教学楼', 'old_teach4': '教学楼',
         # the school's map board (refs/campus/official_map_board.jpg) + owner: the 民族餐厅 merged with the
         # 食堂 (one 餐厅); the tall block north of it is the 女生宿舍
         'dorm16': '女生宿舍', 'xuesheng_canting': '餐厅', 'minzu_canting': '餐厅',
         'bangonglou': '行政楼', 'dierketang': '国际教育中心', 'kejilou': '科技馆',
         'peidian_zonghe': '配电室', 'yitilou': '校史馆',
         'gym': '体育馆', 'nandamen': '南门'}
REMOVED = {'zonghe_jiaoxue': 'not built: the area is a garden (园子)',
           'peidian_zonghe': 'owner: remove the 配电室 block west of the 科技馆'}

# 小会议厅 (owner 2026-12-26: facing the 科技馆's door, a small flight of steps on the left leads up to a glass door: the stepped meeting hall).
# It stands on the drawing's 报告厅 outline, squared off (kejiguan_plan.MX0..MY1). On 2026-12-08 the owner had said there is no
# building west of the 科技馆; the way in described later needs one there. GUESS: its size and outside.
# The covered steps between it and the 科技馆's porch belong to it (owner 2026-12-27: up beside the front door, a glass door, the hall).
MEETING = [[102.6, -1.5], [118.6, -1.5], [118.6, 16.2], [102.6, 16.2], [102.6, 16.0], [95.6, 16.0], [95.6, 13.3], [102.6, 13.3]]


def apply(site):
    notes = []
    keep = []
    for b in site['buildings']:
        if b['id'] in REMOVED:
            notes.append({'id': b['id'], 'name': b['name'], 'note': REMOVED[b['id']], 'polygon': b['polygon']})
            continue
        if b['id'] == 'baogaoting':
            continue
        if b['id'] in NAMES:
            b['name'] = NAMES[b['id']]
        if b['id'] == 'tushuguan':
            b.setdefault('polygon_drawing', b['polygon'])
            b['polygon'] = [[round(x + LIB_DX, 2), y] for x, y in b['polygon_drawing']]
            b['note'] = f'moved {LIB_DX} m west (+X) from the drawing (owner; offset GUESS)'
        keep.append(b)
    keep.append({'id': 'baogaoting', 'name': '小会议厅', 'floors': 1, 'status': 'existing', 'polygon': MEETING, 'note': 'outline from the drawing, squared off'})
    site['buildings'] = keep
    site['removed'] = [r for r in site.get('removed', []) if r['id'] != 'baogaoting']
    site.setdefault('boundary_drawing', site['boundary'])
    site['boundary'] = [[round(x + LIB_DX, 2), y] if BND_Y[0] < y < BND_Y[1] and x > 100 else [x, y]
                        for x, y in site['boundary_drawing']]
    i = min(range(len(site['boundary'])), key=lambda k: abs(site['boundary'][k][0] - COURT_CORNER_OLD[0])
            + abs(site['boundary'][k][1] - COURT_CORNER_OLD[1]))
    south_first = site['boundary'][i - 1][1] > COURT_BEND[1]
    site['boundary'][i:i + 1] = [COURT_BEND, COURT_CORNER] if south_first else [COURT_CORNER, COURT_BEND]
    site.setdefault('removed', [])
    site['removed'] += [n for n in notes if n['id'] not in {r['id'] for r in site['removed']}]
    site['source'] = 'refs/siteplan/site_plan_gov.jpg (总平面布置图 1:500) + owner corrections (site_corrections.py)'
    return site


if __name__ == '__main__':
    site = json.load(open(SITE, encoding='utf-8'))
    apply(site)
    with open(SITE, 'w', encoding='utf-8') as f:
        json.dump(site, f, ensure_ascii=False, indent=1)
    lib = next(b for b in site['buildings'] if b['id'] == 'tushuguan')
    print('patched', SITE, '| library x %.1f..%.1f' % (min(p[0] for p in lib['polygon']), max(p[0] for p in lib['polygon'])),
          '| removed', [r['id'] for r in site['removed']])
