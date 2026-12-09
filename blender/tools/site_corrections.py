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
"""
import os
import json

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SITE = os.path.join(ROOT, 'blender', 'campus', 'site.json')
LIB_DX = 8.0              # library moved west (+X) by this; centre x ~109 -> ~117 (o4_end is 112.7..121.7)
BND_Y = (20.0, 70.0)      # boundary vertices beside the library (campus y) move with it
NAMES = {'old_teach6': '教学楼', 'old_teach4': '教学楼',
         # the school's map board (refs/campus/official_map_board.jpg) + owner: the 民族餐厅 merged with the
         # 食堂 (one 餐厅); the tall block north of it is the 女生宿舍
         'dorm16': '女生宿舍', 'xuesheng_canting': '餐厅', 'minzu_canting': '餐厅',
         'bangonglou': '国际学生公寓', 'dierketang': '国际教育中心', 'kejilou': '科技馆',
         'baogaoting': '学术报告厅', 'peidian_zonghe': '配电室', 'yitilou': '校史馆',
         'gym': '体育馆', 'nandamen': '南门'}
REMOVED = {'zonghe_jiaoxue': 'not built: the area is a garden (园子)',
           # owner (2026-12-08, with the 科技馆 photo): there is no building beside the 科技馆 to the west;
           # trees there (refs/kejiguan/front_recent.jpg, left of the porch)
           'baogaoting': 'owner: no building west of the 科技馆 (trees)',
           'peidian_zonghe': 'owner: remove the 配电室 block west of the 科技馆'}


def apply(site):
    notes = []
    keep = []
    for b in site['buildings']:
        if b['id'] in REMOVED:
            notes.append({'id': b['id'], 'name': b['name'], 'note': REMOVED[b['id']], 'polygon': b['polygon']})
            continue
        if b['id'] in NAMES:
            b['name'] = NAMES[b['id']]
        if b['id'] == 'tushuguan':
            b.setdefault('polygon_drawing', b['polygon'])
            b['polygon'] = [[round(x + LIB_DX, 2), y] for x, y in b['polygon_drawing']]
            b['note'] = f'moved {LIB_DX} m west (+X) from the drawing (owner; offset GUESS)'
        keep.append(b)
    site['buildings'] = keep
    site.setdefault('boundary_drawing', site['boundary'])
    site['boundary'] = [[round(x + LIB_DX, 2), y] if BND_Y[0] < y < BND_Y[1] and x > 100 else [x, y]
                        for x, y in site['boundary_drawing']]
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
