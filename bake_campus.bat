@echo off
rem Bake the campus lighting and export web/public/assets/campus (scene.glb, atlases, light maps).
cd /d "%~dp0"
del /q out\campus\bake_done.txt 2>nul
echo Baking campus... log: out\campus\bake.log
"D:\Tools\Blender\blender-5.2.1-windows-x64\blender.exe" -b out\campus\campus.blend -P blender\tools\bake_export.py -- --out web\public\assets\campus --res 4096 --samples 192 > out\campus\bake.log 2>&1
echo exit %ERRORLEVEL% > out\campus\bake_done.txt
echo Done (exit %ERRORLEVEL%). You can close this window.
pause
