"""Map data for the in-game minimap / full map.

  python blender/tools/make_map.py

Reads blender/campus/site.json (site plan: boundary, buildings + names, streets, track) and
blender/campus/plaza.json (paving, lawns, roads, pool, trees) and writes
web/public/assets/campus/map.json. Campus frame, metres (the web converts three.js x,z -> X=x, Y=-z).
Rerun after trace_siteplan.py or layout_plaza.py.
"""
import os
import json

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
S = json.load(open(os.path.join(ROOT, 'blender/campus/site.json'), encoding='utf-8'))
P = json.load(open(os.path.join(ROOT, 'blender/campus/plaza.json'), encoding='utf-8'))
OUT = os.path.join(ROOT, 'web/public/assets/campus/map.json')


def r(pts):
    return [[round(x, 1), round(y, 1)] for x, y in pts]


def polys(items):
    return [{'ext': r(p['ext'][0]), 'holes': [r(h) for h in p['holes']]} for p in items]


sy = S['street_y']
(a, b), (c, d) = S['south_road']['red_line'], S['south_road']['far_edge']
TREE_R = {'broad': 4.0, 'ginkgo': 2.8, 'cedar': 3.6, 'shrub': 0.8, 'broadw': 4.0, 'bamboo': 1.0, 'cherry': 2.4, 'huai': 4.6, 'strp': 2.0, 'strpr': 2.0}
data = {
    'boundary': r(S['boundary']),
    'streets': [r([(-260, sy['far_edge']), (220, sy['far_edge']), (220, sy['red_line']), (-260, sy['red_line'])]),
                r([a, b, d, c])],
    'roads': polys(P['roads']),
    'paving': polys(P['wucai']) + polys(P['walk']) + polys(P.get('yard', [])),
    'lawn': polys(P['lawn']),
    'pool': P['pool'],
    'trees': [[round(x, 1), round(y, 1), round(TREE_R[v.split('_')[0]] * s, 1)] for v, x, y, _, s in P['trees']],
    'track': S['track'],
    'buildings': [{'id': bd['id'], 'name': bd['name'], 'floors': bd['floors'], 'planned': 'new' in bd['status'],
                   'poly': r(bd['polygon'])} for bd in S['buildings']],
    'gate': [0.0, 0.0],
    # roads that run under a building (drawn over it): 和平门路 through the 4F teaching wing
    'passages': [r([(88.5, 95.0), (99.0, 95.0), (99.0, 114.8), (88.5, 114.8)])],
}
# garden-area houses (plaza.json: 锅炉房 + the row west of it) and the pond
data['buildings'] += [{'id': 'guolufang', 'name': '锅炉房', 'floors': 1, 'planned': False,
                       'poly': r(P['kaishui']['ext'][0])}]
data['buildings'] += [{'id': f'boiler_row_{i}', 'name': '', 'floors': 1, 'planned': False, 'poly': r(q['ext'][0])}
                      for i, q in enumerate(P.get('boiler_row', []))]
data['water'] = polys(P.get('pond', []))
with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
print('wrote', OUT, os.path.getsize(OUT), 'bytes')
