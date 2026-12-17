@echo off
rem Rebuild the campus .blend from the scripts, bake the lighting, export web/public/assets/campus, slim it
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
echo [3/3] Slimming the model for the web (drops data the web never uses; the picture stays the same),
echo       then measuring where NPCs can walk (web\public\assets\campus\nav.png)...
pushd web
if not exist node_modules\@gltf-transform\core call npm install --no-audit --no-fund
call npm run slim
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
