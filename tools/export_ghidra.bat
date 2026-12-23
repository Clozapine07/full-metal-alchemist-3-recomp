@echo off
rem Headless Ghidra pass: import the game ELF, auto-analyse with the R5900
rem language, then run the headless variant of the upstream exporter to produce
rem config\fma3.toml + config\fma3.csv.
rem
rem ROOT must be canonical: Ghidra rejects project paths containing "..".
rem To redo a run: delete ghidra_proj entirely (the import refuses to overwrite
rem an existing program) but keep the ghidra_proj folder itself present.
setlocal
for %%I in ("%~dp0..") do set "ROOT=%%~fI"
set "GHIDRA=%ROOT%\tools\ghidra\ghidra_12.2_PUBLIC"
set "CFG=%ROOT%\config"
set "ELF=%ROOT%\game\SLPM_660.73"

if not exist "%ROOT%\ghidra_proj" (
    echo E_GHIDRA: ghidra_proj folder missing
    exit /b 1
)
if exist "%CFG%\fma3.csv" del /q "%CFG%\fma3.csv"

call "%GHIDRA%\support\analyzeHeadless.bat" "%ROOT%\ghidra_proj" FMA3 ^
    -import "%ELF%" ^
    -processor "r5900:LE:32:default" ^
    -scriptPath "%ROOT%\tools\ghidra_scripts;%ROOT%\ps2recomp\ps2xRecomp\tools\ghidra" ^
    -postScript ExportPS2FunctionsAuto.java "%CFG%\fma3.toml" "%CFG%\fma3.csv" ^
    -analysisTimeoutPerFile 7200

rem analyzeHeadless can exit 0 after a failed import, so trust the artefact.
if not exist "%CFG%\fma3.csv" (
    echo E_GHIDRA: no CSV produced - import or export failed
    exit /b 1
)
echo GHIDRA_EXPORT_OK
