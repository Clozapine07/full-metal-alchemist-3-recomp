@echo off
setlocal
set "CSC=%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%CSC%" set "CSC=%SystemRoot%\Microsoft.NET\Framework\v4.0.30319\csc.exe"
if not exist "%CSC%" (
    echo [ERROR] .NET Framework 4.x C# compiler ^(csc.exe^) not found.
    exit /b 1
)
pushd "%~dp0"
"%CSC%" /nologo /target:winexe /optimize+ /platform:anycpu /reference:System.Windows.Forms.dll /reference:System.Drawing.dll /out:FMA3Launcher.exe FMA3Launcher.cs
if errorlevel 1 (
    echo [ERROR] Build failed.
    popd
    exit /b 1
)
echo [OK] Built "%CD%\FMA3Launcher.exe"
popd
endlocal
