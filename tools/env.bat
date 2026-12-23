@echo off
rem Configures the MSVC x64 + bundled CMake/Ninja environment for this workspace.
rem Deliberately no setlocal: vcvars64 must export LIB/INCLUDE/PATH to the caller.
set "VSROOT=C:\Program Files\Microsoft Visual Studio\18\Community"
set "CMAKE=%VSROOT%\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe"
set "NINJA_DIR=%VSROOT%\Common7\IDE\CommonExtensions\Microsoft\CMake\Ninja"
set "PATH=%NINJA_DIR%;%PATH%"
call "%VSROOT%\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 (
    echo E_VCVARS: failed to initialise MSVC x64 environment
    exit /b 1
)
if not defined LIB (
    echo E_VCVARS: LIB not exported by vcvars64
    exit /b 1
)
