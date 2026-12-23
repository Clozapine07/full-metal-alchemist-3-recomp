@echo off
rem Configure + build the ps2recomp host tools (recompiler, runtime, analyzer).
rem Studio (raylib/imgui GUI) and the test suite stay off for the first pass.
setlocal
call "%~dp0env.bat" || exit /b 1

set "ROOT=%~dp0.."
set "SRC=%ROOT%\ps2recomp"
set "BUILD=%ROOT%\build\ps2x"

"%CMAKE%" -S "%SRC%" -B "%BUILD%" -G Ninja ^
    -DCMAKE_BUILD_TYPE=RelWithDebInfo ^
    -DCMAKE_POLICY_VERSION_MINIMUM=3.5 ^
    -DPS2X_BUILD_STUDIO=OFF ^
    -DPS2X_BUILD_TEST=OFF
if errorlevel 1 (
    echo E_CONFIGURE: cmake configure failed
    exit /b 1
)

"%CMAKE%" --build "%BUILD%" --parallel
if errorlevel 1 (
    echo E_BUILD: compile/link failed
    exit /b 1
)
echo BUILD_OK
