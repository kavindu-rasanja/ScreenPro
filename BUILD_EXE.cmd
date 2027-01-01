@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv || goto failed
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import struct,sys; assert struct.calcsize('P')==8 and sys.version_info[:2]==(3,12)" || goto failed
"%PY%" -m pip install --only-binary=:all: -r requirements.txt || goto failed
"%PY%" -m unittest -v test_screenpro || goto failed
"%PY%" build.py || goto failed
echo.
echo Built "%CD%\dist\ScreenPro\ScreenPro.exe"
echo Keep the entire dist\ScreenPro folder together.
exit /b 0
:failed
echo Build failed. Check the message above and GUIDE.md.
exit /b 1
