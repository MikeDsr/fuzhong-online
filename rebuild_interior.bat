@echo off
rem Rebuild the campus .blend and bake ONLY the teaching building interior (web/public/assets/teach_in) and its
rem classrooms' furniture (web/public/assets/teach_cls) and the canteen (web/public/assets/canteen_in). The campus bake is not touched: use this when only
rem blender/campus/teach_in.py changed. Logs: out\campus\build.log, bake_interior.log, bake_rooms.log.
rem Done marker: out\campus\interior_done.txt
cd /d "%~dp0"
set BLENDER=D:\Tools\Blender\blender-5.2.1-windows-x64\blender.exe
del /q out\campus\interior_done.txt 2>nul
echo [1/3] Building the campus... log: out\campus\build.log
"%BLENDER%" -b --factory-startup --python-exit-code 1 -P blender\campus\build_campus.py -- --cams none > out\campus\build.log 2>&1
if errorlevel 1 (echo build failed %ERRORLEVEL% > out\campus\interior_done.txt & echo Build failed, see out\campus\build.log & pause & exit /b 1)
echo [2/3] Baking the teaching building interior... log: out\campus\bake_interior.log
"%BLENDER%" -b out\campus\campus.blend -P blender\tools\bake_export.py -- --only teach_in --out web\public\assets\teach_in --res 4096 --samples 384 > out\campus\bake_interior.log 2>&1
if errorlevel 1 (echo interior bake failed %ERRORLEVEL% > out\campus\interior_done.txt & echo Interior bake failed, see out\campus\bake_interior.log & pause & exit /b 1)
echo [3/3] Baking the classrooms' furniture... log: out\campus\bake_rooms.log
"%BLENDER%" -b out\campus\campus.blend -P blender\tools\bake_export.py -- --only teach_cls --out web\public\assets\teach_cls --res 2048 --samples 384 > out\campus\bake_rooms.log 2>&1
if errorlevel 1 (echo rooms bake failed %ERRORLEVEL% > out\campus\interior_done.txt & echo Classroom bake failed, see out\campus\bake_rooms.log & pause & exit /b 1)
echo [4/4] Baking the canteen interior... log: out\campus\bake_canteen.log
"%BLENDER%" -b out\campus\campus.blend -P blender\tools\bake_export.py -- --only canteen_in --out web\public\assets\canteen_in --res 4096 --samples 384 > out\campus\bake_canteen.log 2>&1
if errorlevel 1 (echo canteen bake failed %ERRORLEVEL% > out\campus\interior_done.txt & echo Canteen bake failed, see out\campus\bake_canteen.log & pause & exit /b 1)
echo exit 0 > out\campus\interior_done.txt
echo Done. You can close this window.
pause
