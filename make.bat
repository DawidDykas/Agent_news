@echo off
setlocal EnableExtensions
pushd "%~dp0"

REM Build the Sphinx documentation on Windows.
REM Usage: make.bat [build^|html^|clean^|open^|help]

set "TARGET=%~1"
if "%TARGET%"=="" set "TARGET=build"

if /I "%TARGET%"=="help" goto help
if /I "%TARGET%"=="open" goto open
if /I "%TARGET%"=="clean" goto clean
if /I "%TARGET%"=="build" goto html
if /I "%TARGET%"=="html" goto html

echo [docs] Unknown target: %TARGET%
goto help

:setup
where uv >nul 2>nul
if not errorlevel 1 (
    echo [docs] Syncing documentation dependencies with uv...
    set "UV_PYTHON_DOWNLOADS=automatic"
    uv sync --extra docs
    if errorlevel 1 goto error
    set "SPHINX=uv run sphinx-build"
    goto setup_done
)

where python >nul 2>nul
if errorlevel 1 (
    echo [docs] Python was not found on PATH.
    goto error
)

echo [docs] uv not found; using python -m pip...
python -c "import sphinx" >nul 2>nul
if errorlevel 1 (
    python -m pip install --upgrade pip
    if errorlevel 1 goto error
    python -m pip install -e ".[docs]"
    if errorlevel 1 goto error
)
set "SPHINX=python -m sphinx"

:setup_done
exit /b 0

:html
call :setup
if errorlevel 1 goto error
echo [docs] Building HTML documentation...
%SPHINX% -M html docs docs\_build %SPHINXOPTS%
if errorlevel 1 goto error
echo [docs] Output: docs\_build\html\index.html
goto done

:clean
call :setup
if errorlevel 1 goto error
echo [docs] Cleaning documentation output...
%SPHINX% -M clean docs docs\_build
if errorlevel 1 goto error
goto done

:open
if not exist "docs\_build\html\index.html" (
    echo [docs] No build found. Run "make.bat build" first.
    goto error
)
start "" "docs\_build\html\index.html"
goto done

:help
echo Usage: make.bat [build^|html^|clean^|open^|help]
echo.
echo   build  Build HTML documentation (default).
echo   html   Same as build.
echo   clean  Remove generated output.
echo   open   Open the generated index.html.
echo   help   Show this message.
goto done

:error
popd
endlocal
exit /b 1

:done
popd
endlocal
exit /b 0
