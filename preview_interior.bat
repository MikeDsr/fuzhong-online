@echo off
rem Look at the teaching building interior (work in progress) in Blender: builds out\campus\campus.blend
rem (the same build as rebuild_and_bake.bat, without the bake), then opens it with a live render
rem and a viewpoint list in the sidebar (N key). Log: out\campus\build_interior.log
cd /d "%~dp0"
set BLENDER=D:\Tools\Blender\blender-5.2.1-windows-x64\blender.exe
echo Building the campus with the interior (about 2 minutes)... log: out\campus\build_interior.log
"%BLENDER%" -b --factory-startup --python-exit-code 1 -P blender\campus\build_campus.py -- --cams none > out\campus\build_interior.log 2>&1
if errorlevel 1 (echo Build failed, see out\campus\build_interior.log & pause & exit /b 1)
echo Opening Blender...
start "" "%BLENDER%" out\campus\campus.blend -P blender\tools\preview_interior.py
