@echo off
rem Runs one small script against the already-imported FMA3 program (no re-analysis).
setlocal
for %%I in ("%~dp0..") do set "ROOT=%%~fI"
set "GHIDRA=%ROOT%\tools\ghidra\ghidra_12.2_PUBLIC"
call "%GHIDRA%\support\analyzeHeadless.bat" "%ROOT%\ghidra_proj" FMA3 ^
    -process ^
    -noanalysis ^
    -scriptPath "%ROOT%\tools\ghidra_scripts" ^
    -postScript %*
if errorlevel 1 (
    echo E_GHIDRA_SCRIPT: failed
    exit /b 1
)
echo GHIDRA_SCRIPT_OK
ddSD