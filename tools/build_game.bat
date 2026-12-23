@echo off
rem Configures and builds the game executable from a generated C++ directory.
rem   %1  build subdirectory under build\   (default: game)
rem   %2  absolute path to the generated C++ directory (default: <root>\recomp_out)
setlocal
call "%~dp0env.bat" || exit /b 1
for %%I in ("%~dp0..") do set "ROOT=%%~fI"

set "BUILDSUB=%~1"
if "%BUILDSUB%"=="" set "BUILDSUB=game"
set "RECOMP=%~2"
if "%RECOMP%"=="" set "RECOMP=%ROOT%\recomp_out"

echo BUILDSUB=%BUILDSUB%
echo RECOMP=%RECOMP%

"%CMAKE%" -S "%ROOT%" -B "%ROOT%\build\%BUILDSUB%" -G Ninja ^
    -DCMAKE_BUILD_TYPE=RelWithDebInfo ^
    -DCMAKE_POLICY_VERSION_MINIMUM=3.5 ^
    -DFMA3_RECOMP_DIR="%RECOMP%" ^
    -DPS2X_RUNNER_UNITY_BUILD_BATCH_SIZE=64
if errorlevel 1 (
    echo E_CONFIGURE: game configure failed
    exit /b 1
)

"%CMAKE%" --build "%ROOT%\build\%BUILDSUB%" --parallel
if errorlevel 1 (
    echo E_BUILD: game compile/link failed
    exit /b 1
)
echo GAME_BUILD_OK
