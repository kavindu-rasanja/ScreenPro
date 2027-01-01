@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
if not exist "BUILD_EXE.cmd" goto missing
if not exist "ScreenPro.iss" goto missing
if not exist "requirements.txt" goto missing
if not exist "logo.svg" goto missing
if not exist "recorder.py" goto missing

rem Set ISCC to the full path to ISCC.exe if using a custom installation.
if defined ISCC if exist "%ISCC%" goto compiler
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ISCC%" goto compiler
set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%ISCC%" goto compiler
set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if exist "%ISCC%" goto compiler
for %%I in (ISCC.exe) do set "ISCC=%%~$PATH:I"
if defined ISCC goto compiler
echo Inno Setup 6.3 or later is required on the build PC.
echo Install it from https://jrsoftware.org/isdl.php and run this command again.
exit /b 1

:compiler
echo [1/2] Testing and building the Windows application...
call BUILD_EXE.cmd
if errorlevel 1 goto failed
if not exist "dist\ScreenPro\ScreenPro.exe" goto failed
if not exist "dist\ScreenPro\_internal\logo.svg" goto failed
if not exist "build\ScreenPro.ico" goto failed
echo [2/2] Packaging ScreenPro with Inno Setup...
"%ISCC%" "ScreenPro.iss"
if errorlevel 1 goto failed
if not exist "installer\ScreenPro-Setup-1.3.1-x64.exe" goto failed
echo.
echo Setup ready: "%CD%\installer\ScreenPro-Setup-1.3.1-x64.exe"
echo Copy only this setup EXE to the destination PC.
exit /b 0

:missing
echo Copy all patch files into the ScreenPro source folder first.
exit /b 1

:failed
echo Setup build failed. Review the first error above and see GUIDE.md.
exit /b 1
