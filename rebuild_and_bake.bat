@echo off
rem Rebuild the campus .blend from the scripts, bake the lighting, export web/public/assets/campus (and the
rem teaching building interior to web/public/assets/teach_in and its classrooms' furniture to
rem web/public/assets/teach_cls), slim it
rem measure the NPCs' walkable grid and make the phone tier's model.
rem Logs: out\campus\build.log, out\campus\bake.log. Done marker: out\campus\bake_done.txt
cd /d "%~dp0"
set BLENDER=D:\Tools\Blender\blender-5.2.1-windows-x64\blender.exe
del /q out\campus\bake_done.txt 2>nul
echo [1/3] Building the campus... log: out\campus\build.log
"%BLENDER%" -b --factory-startup --python-exit-code 1 -P blender\campus\build_campus.py -- --cams x_air,g_pond,x_gym --samples 64 --scale 50 > out\campus\build.log 2>&1
if errorlevel 1 (echo build failed %ERRORLEVEL% > out\campus\bake_done.txt & echo Build failed, see out\campus\build.log & pause & exit /b 1)
echo [2/3] Baking... log: out\campus\bake.log
"%BLENDER%" -b out\campus\campus.blend -P blender\tools\bake_export.py -- --out web\public\assets\campus --res 4096 --samples 192 > out\campus\bake.log 2>&1
if errorlevel 1 (echo bake failed %ERRORLEVEL% > out\campus\bake_done.txt & echo Bake failed, see out\campus\bake.log & pause & exit /b 1)
echo [2b/3] Baking the teaching building interior... log: out\campus\bake_interior.log
"%BLENDER%" -b out\campus\campus.blend -P blender\tools\bake_export.py -- --only teach_in --out web\public\assets\teach_in --res 4096 --samples 384 > out\campus\bake_interior.log 2>&1
if errorlevel 1 (echo interior bake failed %ERRORLEVEL% > out\campus\bake_done.txt & echo Interior bake failed, see out\campus\bake_interior.log & pause & exit /b 1)
echo [2c/3] Baking the classrooms' furniture... log: out\campus\bake_rooms.log
"%BLENDER%" -b out\campus\campus.blend -P blender\tools\bake_export.py -- --only teach_cls --out web\public\assets\teach_cls --res 2048 --samples 384 > out\campus\bake_rooms.log 2>&1
if errorlevel 1 (echo rooms bake failed %ERRORLEVEL% > out\campus\bake_done.txt & echo Classroom bake failed, see out\campus\bake_rooms.log & pause & exit /b 1)
echo [2d/3] Baking the canteen interior... log: out\campus\bake_canteen.log
"%BLENDER%" -b out\campus\campus.blend -P blender\tools\bake_export.py -- --only canteen_in --out web\public\assets\canteen_in --res 4096 --samples 384 > out\campus\bake_canteen.log 2>&1
if errorlevel 1 (echo canteen bake failed %ERRORLEVEL% > out\campus\bake_done.txt & echo Canteen bake failed, see out\campus\bake_canteen.log & pause & exit /b 1)
echo [2e/3] Baking the dormitories' interior... log: out\campus\bake_dorm.log
"%BLENDER%" -b out\campus\campus.blend -P blender\tools\bake_export.py -- --only dorm_in --out web\public\assets\dorm_in --res 4096 --samples 384 > out\campus\bake_dorm.log 2>&1
if errorlevel 1 (echo dorm bake failed %ERRORLEVEL% > out\campus\bake_done.txt & echo Dormitory bake failed, see out\campus\bake_dorm.log & pause & exit /b 1)
echo [2f/3] Baking the gym's interior... log: out\campus\bake_gym.log
"%BLENDER%" -b out\campus\campus.blend -P blender\tools\bake_export.py -- --only gym_in --out web\public\assets\gym_in --res 4096 --samples 384 > out\campus\bake_gym.log 2>&1
if errorlevel 1 (echo gym bake failed %ERRORLEVEL% > out\campus\bake_done.txt & echo Gym bake failed, see out\campus\bake_gym.log & pause & exit /b 1)
echo [2g/3] Baking the library's interior... log: out\campus\bake_library_in.log
"%BLENDER%" -b out\campus\campus.blend -P blender\tools\bake_export.py -- --only library_in --out web\public\assets\library_in --res 4096 --samples 384 > out\campus\bake_library_in.log 2>&1
if errorlevel 1 (echo library_in bake failed %ERRORLEVEL% > out\campus\bake_done.txt & echo Bake failed, see out\campus\bake_library_in.log & pause & exit /b 1)
echo [2h/3] Baking the science building's interior... log: out\campus\bake_kjg_in.log
"%BLENDER%" -b out\campus\campus.blend -P blender\tools\bake_export.py -- --only kjg_in --out web\public\assets\kjg_in --res 4096 --samples 384 > out\campus\bake_kjg_in.log 2>&1
if errorlevel 1 (echo kjg_in bake failed %ERRORLEVEL% > out\campus\bake_done.txt & echo Bake failed, see out\campus\bake_kjg_in.log & pause & exit /b 1)
echo [3/3] Slimming the model for the web (drops data the web never uses; the picture stays the same),
echo       then measuring where NPCs can walk (web\public\assets\campus\nav.png)...
pushd web
if not exist node_modules\@gltf-transform\core call npm install --no-audit --no-fund
call npm run slim -- public/assets/gym_in/scene.glb public/assets/library_in/scene.glb public/assets/kjg_in/scene.glb
set SLIM=%ERRORLEVEL%
if %SLIM%==0 call npm run nav
if %SLIM%==0 set SLIM=%ERRORLEVEL%
rem the phone (low) quality tier: scene_low.glb with 2K colour atlases (tools/tiers.mjs)
if %SLIM%==0 call npm run tiers
if %SLIM%==0 set SLIM=%ERRORLEVEL%
popd
echo exit %SLIM% > out\campus\bake_done.txt
echo Done (exit %SLIM%). You can close this window.
pause
