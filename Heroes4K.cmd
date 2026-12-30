@echo off
setlocal
set "app=%~dp0Heroes4K.pyzw"
if not exist "%app%" set "app=%~dp0launcher.py"
if not exist "%app%" (
    echo Put this launcher beside Heroes4K.pyzw or the source checkout's launcher.py.
    pause
    exit /b 1
)
where /q pyw.exe
if not errorlevel 1 (
    start "" pyw.exe -3 "%app%"
    exit /b
)
for %%v in (315 314 313 312 311 310 39) do (
    if exist "%LOCALAPPDATA%\Programs\Python\Python%%v\pythonw.exe" (
        start "" "%LOCALAPPDATA%\Programs\Python\Python%%v\pythonw.exe" "%app%"
        exit /b
    )
)
where /q pythonw.exe
if not errorlevel 1 (
    start "" pythonw.exe "%app%"
    exit /b
)
echo Install Python 3.9 or later with Tcl/Tk, then run this launcher again.
pause
exit /b 1
