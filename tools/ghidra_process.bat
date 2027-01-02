@echo off
rem Runs one small script against the already-imported FMA3 program (no re-analysis).
rem If the GUI has the project open (FMA3.lock present), the call is made against a
rem throwaway temp copy instead of failing with LockException.
setlocal
for %%I in ("%~dp0..") do set "ROOT=%%~fI"
set "GHIDRA=%ROOT%\tools\ghidra\ghidra_12.2_PUBLIC"
set "PROJ=%ROOT%\ghidra_proj"
if exist "%ROOT%\ghidra_proj\FMA3.lock" (
    set "PROJ=%TEMP%\fma3_gh_%RANDOM%%RANDOM%"
    robocopy "%ROOT%\ghidra_proj" "%PROJ%" /E /NFL /NDL /NJH /NJS /NP >nul
    if exist "%PROJ%\FMA3.lock" del /q "%PROJ%\FMA3.lock"
    if exist "%PROJ%\FMA3.lock~" del /q "%PROJ%\FMA3.lock~"
    if exist "%PROJ%\FMA3.rep\~index.dat" del /q "%PROJ%\FMA3.rep\~index.dat"
)
call "%GHIDRA%\support\analyzeHeadless.bat" "%PROJ%" FMA3 ^
    -process ^
    -noanalysis ^
    -scriptPath "%ROOT%\tools\ghidra_scripts" ^
    -postScript %*
set "RC=%ERRORLEVEL%"
if not "%PROJ%"=="%ROOT%\ghidra_proj" (
    if exist "%PROJ%" rmdir /s /q "%PROJ%" >nul 2>nul
)
if not "%RC%"=="0" (
    echo E_GHIDRA_SCRIPT: failed
    exit /b 1
)
echo GHIDRA_SCRIPT_OK