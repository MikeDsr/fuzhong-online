# 附中校园 — realistic campus web game

A walkable, eventually multiplayer, web game of 西北师范大学附属中学 (Lanzhou). The environment should be
recognisably real (layout, proportions, photo-matched details). Characters are original blocky figures.
The final form is a URL you open and play. The owner is a high-school student who wants AI to write
nearly all of it; they supply photos and say what differs from reality.

## Layout
- `refs/` — reference photos and map screenshots (one folder per area). They are ground truth.
- `blender/lib/cbuild.py` — shared procedural helpers: MB mesh builder, `mat()`, `wall()` with
  openings, `HipRoof` (Chinese hip roof with tiles, ridges, rafters), trees, daylight, cameras.
- `blender/<area>/build_<area>.py` — one script per building or area. Dimensions are constants at
  the top. It writes `out/<area>/` (renders, .blend).
- `refs/siteplan/site_plan_gov.jpg` — the published 总平面布置图 (1:500, surveyed coordinates): ground truth
  for the campus layout. `blender/tools/trace_siteplan.py` calibrates it (8 survey points, <0.25 m) and
  writes `blender/campus/site.json` (footprints, floors, boundary, streets, 400 m track).
  `blender/tools/site_corrections.py` applies the owner's corrections on top (教学楼 name, library moved
  west, the planned 综合教学楼 is a garden 园子) — trace_siteplan.py calls it.
- Era (owner): model the campus as it was before the 综合教学楼 construction (started 2025-04) — the 园子 stays, the new building is never added. Prefer reference photos from before 2025-04. `refs/web_sources.md` lists the web sources found so far.
- Directions as the owner says them: the gate is 北 (campus −Y), so +X = 西, −X = 东.
- `blender/campus/build_campus.py` — whole campus from site.json, with the detailed gate placed in it.
  World frame = campus frame: origin at the north gate's roof centre, +Y into campus (SSW), +X along
  十里店南街 (WNW). Building looks are placeholders unless a building has photos.
- `blender/campus/teach_old.py` — 教学楼 (原有教学楼 on the site plan) modelled from refs/teach_old/ photos (incl. two drone top-downs):
  6F square centre block with half-cylinder glass bays front and back, porch + fan of steps, dome on a
  red drum, 5F wings (front arcade, rear arched windows, AC units), end towers, balconies, badge.
  Footprint as boxes, façade patterns per box tag. Cams t_aerial/t_plaza/t_track/t_rear/t_top match the
  photos; side-by-sides go to out/teach_old/.
- `blender/tools/layout_plaza.py` (shapely) → `blender/campus/plaza.json`: 五彩广场 paths, lawns, kerbs,
  roads (main road, fire lane, forecourt), pool, furniture and every tree placement.
  Also the rough 园子 (garden) south of the teaching building and the lane/apron by the library.
  `blender/campus/plaza.py` builds it; `blender/tools/make_textures.py` generates the tileable ground and
  leaf-cluster textures in `blender/campus/tex/` (deterministic). Cams p_north/p_gate/p_walk/p_turn; garden/south: g_lane, g_pond, g_pav,
  g_arch, x_south, x_gym, x_gate, x_stone, x_air.
- `blender/campus/sports.py` — rubber apron, the iron fence (north: black with a ring band; west: green
  without the display boards (owner); one gate SE of 教学楼), 五城路 signpost/banner lamps, flagpoles, table tennis, and the
  五彩广场 garden pieces (科學 SCIENCE sculpture, stone book, benches). `stand.py` — 主席台 (red podium,
  mural wall, tensile canopy, trusses; platform 5 m deep and walkable — owner). `library.py` — 佳賢圖書館 (brick arched bays, portal, timber
  cylinder). Field/track surfaces are `track()` in build_campus.py (natural grass, no pitch lines).
  `blender/tools/make_sports_tex.py` makes their textures (turf, rubber, brick, stone base, the mural,
  signpost, plaque, sculpture panels, flag) — every word on them is copied from a photo.
  Cams s_stand/s_north/s_teach/s_road/s_sign and l_front/l_portal/l_plaza/l_sculpt match the photos.
- `refs/campus/official_map_board.jpg` — the school's own map board (map up = south): building and road
  names (五城路, 玄风桥路, 和平门路, 城固路). Outdated in places (owner): no basketball court by the south
  gate, 民族餐厅 merged into the one 餐厅, the tall block north of it is 女生宿舍, ignore 教师公寓 and the
  浴室/卫生间 labels. Names go through site_corrections.py NAMES.
- Terrain (owner): the south part (排球场, 城固路, 体育馆, south 和平门路, 南门) is ~2.5 m lower; the strip north
  of the track (flags, table tennis) is a rectangular concrete platform 0.5 m up. The ramp down to the
  volleyball courts hugs the back of the 主席台 (east of it: a vertical drop); the 园子's south part slopes
  down naturally to the road round the gym (zone garden_slope, no wall); no railings along any drop.
  terrain.apply(): ground-like meshes take the level under each vertex; fences/nets/posts take the highest
  level within 0.35 m (they stand on top of a wall), sampled per connected piece (long pieces on their centre
  line, short ones rigid: owner, rails must not stretch); objects up in the air move rigidly. ground_far is
  built per zone after it (plaza.json terrain 'far'). layout_plaza.py writes
  zones (planes) + cliffs to plaza.json 'terrain'; `blender/campus/terrain.py` moves every object onto it
  after the flat build (whole objects, or per vertex with cuts along zone edges) and builds the retaining
  walls/railings. Objects on the low level with exact heights (gym, bridge) are built after it.
- `blender/campus/garden.py` — 园子 + the 锅炉房 lane (owner photos in chat): moon-gate walls, boiler house
  with the open-air tap troughs under a canopy, a row of similar houses west of it, 鸿宇 pavilion, pond with
  balustrade, taihu rock, hedges, west-facing stone arch gate. `south.py` — 南门 (gold name, badge), the name
  boulder, 体育馆 (colonnade, space frame, red stair tower) and the walkable bridge from its 2F to the ground.
  Courts: sports.courts(). Bake groups 'garden'/'south' and light map light_c. Owner (2026-12-06): east to
  west the row is a low row house, the bamboo bed + lane (moon gates), the taller 锅炉房/开水房 with the
  taps on its brick lane wall, then the other row houses; the houses' north walls line the yard (the lane
  wall only closes the lane mouth); garden walls 0.6 m with a stone plinth and brick piers (wall_dress). 体育馆 has
  two storeys; the bridge deck is at the 2nd floor (+5.3 m over the gym's ground). The 旧校门 (triple
  arch, pointed pillars, lamps; 附中十六景 photos) is the garden's west gate; lotus pads on the pond (=未名湖);
  日晷 + 嘉量 south of the teaching building, 孔子 by the pond (garden.sculptures). 教学楼 rear: flat, a flat
  glass door on the axis with steps (no rear glass bay), no trees in front of it.
- 和平门路 runs through the 4F wing of the teaching building (owner): teach_old.PASSAGE opens its ground
  floor (plastered tunnel 10.5 m wide, ground + first floor open, 7.35 m clear: owner; no lamps: owner), PASS_ROAD in layout_plaza.py, map.json 'passages'.
- Bake: metallic materials are turned into a diffuse colour for the bake (a baked metal is black), except
  `fence_*` (owner: the iron fences keep their original dark look); gold
  lettering is material gold_leaf (lit live in the web). Large flat quads must not be vertex-baked (an object name containing a DENSE_KEYS key such as `_canopy` or `tap_` is: hence `water_shelter`).
  `rebuild_and_bake.bat` (double-click) rebuilds the .blend and bakes (logs in out/campus/).
- `blender/campus/kejiguan.py` — 科技馆 (kejilou) from refs/kejiguan/ (owner photos). Owner: only the entrance part
  (x 80..102.6) looks like the photo, pulled back in line with 国际学生公寓 (south face y 13.3); the rest of the
  site-plan block is a plain campus building (kejilou_east). Maroon tiles, white bands,
  raised ground floor on split stone, granite porch near the west end with gold 科技館 on the fascia, three
  glass doors, lanterns, a blank dark plaque (its text is not legible), a wide flight of 8 steps.
  `blender/campus/girls_dorm.py` — 女生宿舍 (dorm16) from refs/dorm/: cream tiles, brown full-height fins,
  open frame storey on top, end walls with a small-window column and a brown stair strip.
- `blender/campus/boundary.py` — enclosure along site.json 'boundary' wherever no building stands on it:
  owner: only the open stretches, nothing in front of buildings, joined to the building walls; short gaps
  between buildings closed corner to corner. Street sides (north, south): 0.9 m stone base wall + iron
  railing between piers; neighbour sides: plastered wall with tile coping (heights/styles GUESS).
- Boundary runs skip roads that run out through the red line (gate openings); the south run is set 2.1 m in,
  in line with the 南门's outer face (owner: no second layer behind the gate).
- layout_plaza.cliffs() judges the neighbour zone every <= 2 m along an outline edge (one edge can border
  several zones: the 和平门路 ramp beside the garden); bake_export welds the light-map group before unwrapping
  (separate quads unwrapped into tiny islands that baked black: wedges on the field).
- Removed (owner, site_corrections.REMOVED): 学术报告厅 / 配电室 blocks west of the 科技馆 -> trees there.
- 主席台: platform only BACK = 1.3 m behind the mural wall (owner), one row of canopy columns; R3 hugs it.
- Stand side boards (stand.py, owner photo refs/stand/boards_from_field_west.jpg): printed boards north and
  south of the 主席台 in line with its mural wall (owner), continuous, the south run to y ~212, textures from make_sports_tex.side_board(); their slogans
  are not legible -> left out. A row of trees behind them (layout_plaza, own RNG).
- Hedges (owner: no green boxes): trees.hedge() dresses every hedge polygon with small-leaf cards over a
  dark core, one glb variant per hedge (hedge_N), terrain baked into the vertices; trees.ts uses the core as
  the collider. Garden benches removed (owner); their spots stay as clearings.
- `blender/lib/trees.py` — procedural trees (broadleaf 槐/白蜡, 银杏, 雪松, shrubs, bamboo): branch cylinders + alpha
  leaf cards with bent normals and AO vertex colours. Placed as collection instances (they shade the
  bake); exported per variant to `web/public/assets/trees/*.glb` + `assets/campus/trees.json`, drawn as
  InstancedMesh by `web/src/trees.ts`.
- `web/src/grass.ts` — 3D grass blades on the football field (instanced, wrap around the camera, wind,
  pushed aside by the player). Blade colour = the baked ground under it, captured once from above.
  The turf texture colour (make_sports_tex.grass_field) is solved through AgX to match the photos.
- `blender/tools/make_map.py` → `web/public/assets/campus/map.json` (site plan + plaza layout, building
  names); `web/src/minimap.ts` draws the heading-up minimap and the full map (M key / tap the minimap).
  Rerun it after changing site.json or plaza.json.
- Materials named `detail_<tex>` (paving, grass, asphalt, granite) keep a world-space UV layer `detail`;
  the baker bakes only their light into `light.webp` / `light_b.webp` (sports + library) on the 2nd UV
  set and the web multiplies it by the sharp texture (`lbaked_*` materials; bake.json `lightMaps`). Pictures
  (mural, signs) are detail materials too, with their own 0..1 `detail` UVs.
- `blender/tools/bake_export.py` — bakes Cycles lighting into WebP atlases and exports
  `web/public/assets/<area>/scene.glb` (Draco).
- `web/` — Vite + TypeScript + three.js client. `src/world.ts` (loading, materials, BVH colliders,
  doors), `src/player.ts` (capsule controller with 0.45 m step-up, blocky avatar, cameras), `src/input.ts`
  (keyboard/mouse/touch).

## Commands
Blender is at `D:/Tools/Blender/blender-5.2.1-windows-x64/blender.exe` (5.2 LTS). The GPU is an RTX 5070
Laptop (OptiX).
```
# model + preview renders (cams are listed in the script; scale is a % of full size)
blender -b --factory-startup -P blender/gate/build_gate.py -- --cams p5,hero --samples 96 --scale 60
# campus: trace the plan (needs opencv), textures + plaza layout (needs shapely), build, bake
python blender/tools/trace_siteplan.py
python blender/tools/make_textures.py && python blender/tools/layout_plaza.py && python blender/tools/make_map.py
blender -b --factory-startup -P blender/campus/build_campus.py -- --cams air,inside,track --samples 64 --scale 50
blender -b out/campus/campus.blend -P blender/tools/bake_export.py -- --out web/public/assets/campus --res 4096 --samples 192
# bake + export for the web (a few minutes)
blender -b out/gate/gate.blend -P blender/tools/bake_export.py -- --out web/public/assets/gate --res 4096 --samples 256
# web
cd web && npm run dev        # http://localhost:5173 (also on the LAN, for testing on a phone)
cd web && npm run typecheck && npm run build
```

## Conventions
- Blender axes: +X right, +Y into campus, +Z up, metres; building fronts face -Y.
  three.js gets (x, z, -y), so the street is +Z in the browser.
- Static lighting is baked (`baked_*` materials become MeshBasicMaterial, toneMapped=false; the atlas
  is saved through AgX so it matches the Cycles renders). Live lights only affect players and glass.
- Object names starting `door_` are interactive: the origin is on the hinge, and the custom prop
  `door_swing` is the opening angle in degrees. Material `clear_glass` is rendered live.
- Workflow for a new area: photos go in refs/ → script → render from the photo angles → compare
  → user feedback → bake → web. Say clearly which parts are guesses with no photo, and ask for
  photos of them. Never invent signs or text.
- Keep the code text-based and AI-editable. Design for multiplayer later: NPCs will be
  deterministic from the school clock and timetable, and the server will sync only players.
