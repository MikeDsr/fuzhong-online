@echo off
rem Rebuild the campus .blend from the scripts, then bake the lighting and export web/public/assets/campus.
rem Logs: out\campus\build.log, out\campus\bake.log. Done marker: out\campus\bake_done.txt
cd /d "%~dp0"
set BLENDER=D:\Tools\Blender\blender-5.2.1-windows-x64\blender.exe
del /q out\campus\bake_done.txt 2>nul
echo [1/2] Building the campus... log: out\campus\build.log
"%BLENDER%" -b --factory-startup --python-exit-code 1 -P blender\campus\build_campus.py -- --cams x_air,g_pond,x_gym --samples 64 --scale 50 > out\campus\build.log 2>&1
if errorlevel 1 (echo build failed %ERRORLEVEL% > out\campus\bake_done.txt & echo Build failed, see out\campus\build.log & pause & exit /b 1)
echo [2/2] Baking... log: out\campus\bake.log
"%BLENDER%" -b out\campus\campus.blend -P blender\tools\bake_export.py -- --out web\public\assets\campus --res 4096 --samples 192 > out\campus\bake.log 2>&1
echo exit %ERRORLEVEL% > out\campus\bake_done.txt
echo Done (exit %ERRORLEVEL%). You can close this window.
pause
