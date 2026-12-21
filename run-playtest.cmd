@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "ERRORLEVEL="
set "RANDOM="
rem Keep the source path free of a trailing slash for Windows argument quoting.
for %%D in ("%~dp0.") do set "src=%%~fD"
if not exist "%src%\SihaiAI.exe" goto missing
if not exist "%src%\mod\sihai.mod" goto missing
if /i "%PROCESSOR_ARCHITECTURE%"=="AMD64" goto findGame
if /i "%PROCESSOR_ARCHITEW6432%"=="AMD64" goto findGame
echo This playtest requires Windows x64.
goto failed

:findGame
rem Optional mode followed by at most one game executable. Never accept a save path.
set "mode=--menu"
if /i "%~1"=="--menu" goto takeMode
if /i "%~1"=="--play" (
    set "mode=--play"
    goto takeMode
)
if /i "%~1"=="--resume" (
    set "mode=--resume"
    goto takeMode
)
goto gameArg

:takeMode
shift /1
:gameArg
if not "%~2"=="" goto invalid
set "game=%~1"
if defined game goto validate
set "steam="
for /f "tokens=2,*" %%A in ('%SystemRoot%\System32\reg.exe query "HKCU\Software\Valve\Steam" /v SteamPath 2^>nul') do if /i "%%A"=="REG_SZ" set "steam=%%B"
if defined steam call :scan
if defined game goto validate
set "steam=%ProgramFiles(x86)%\Steam"
call :scan
if defined game goto validate
set "steam=%ProgramFiles%\Steam"
call :scan
if defined game goto validate

:manual
echo Steam library search did not locate Stellaris.
echo Paste the absolute path or drop stellaris.exe here. Enter cancels.
set "game="
set /p "game=Game executable: "
if not defined game goto invalid

:validate
setlocal EnableDelayedExpansion
if "!src:~-1!"=="\" set "src=!src:~0,-1!"
set "game=!game:"=!"
set "game=!game:/=\!"
if not "!game:~1,2!"==":\" goto invalid
if /i not "!game:~-14!"=="\stellaris.exe" goto invalid
if not exist "!game!" goto invalid
if exist "!game!\" goto invalid
set "profile=!src!\SihaiSession.!RANDOM!.!RANDOM!.!RANDOM!"
if exist "!profile!" goto collision
rem Only explicit --resume inspects the legacy import folder.
if not "!mode!"=="--resume" goto launch
if not exist "!src!\import\" goto invalidImport
if not exist "!src!\import\continue.sav" goto invalidImport
if exist "!src!\import\continue.sav\" goto invalidImport
echo Found import\continue.sav. Use a backup of a single-player non-Ironman save only.
echo Difficulty rules may change. Select the isolated copy in Load Game.
"!SystemRoot!\System32\choice.exe" /C YN /N /M "Continue with a new isolated copy? [Y/N] "
if not "!errorlevel!"=="1" goto cancelled

:launch
echo Game: "!game!"
echo New profile: "!profile!"
if "!mode!"=="--menu" (
    echo The game will show your real local saves. Overwriting or deleting them affects the originals.
    echo Choose New Game or Load Game from the main menu.
)
"!src!\SihaiAI.exe" !mode! "!src!" "!profile!" "!game!" 2200 500 86400
set "rc=!errorlevel!"
if "!rc!"=="0" exit /b 0
echo SihaiAI exited with status !rc!. No retry.
pause
exit /b !rc!

:scan
set "steam=%steam:/=\%"
set "library=%steam%"
call :probe
if defined game exit /b 0
if not exist "%steam%\steamapps\libraryfolders.vdf" exit /b 0
rem Current Steam library entries have a quoted path key and a quoted value.
for /f "usebackq tokens=1,*" %%A in ("%steam%\steamapps\libraryfolders.vdf") do (
    if /i "%%~A"=="path" if not defined game (
        set "library=%%~B"
        call :probe
    )
)
exit /b 0

:probe
if not defined library exit /b 0
set "library=%library:\\=\%"
if not "%library:~1,2%"==":\" exit /b 0
if exist "%library%\steamapps\common\Stellaris\stellaris.exe" set "game=%library%\steamapps\common\Stellaris\stellaris.exe"
exit /b 0

:cancelled
echo Cancelled. No game launched.
exit /b 0
:invalidImport
echo Resume cancelled. Expected a regular file at import\continue.sav.
echo Show file extensions in Explorer and check for continue.sav.sav.
echo Run without --resume for the main menu, or use --play for an isolated game.
goto failed
:missing
echo Missing SihaiAI.exe or mod\sihai.mod. Extract the complete Windows package first.
goto failed
:invalid
echo No valid local absolute path to stellaris.exe. Nothing was launched.
goto failed
:collision
echo The generated profile path already exists. Nothing was overwritten.
:failed
pause
exit /b 1
