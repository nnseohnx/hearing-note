@echo off
chcp 65001 > nul
cd /d "%~dp0"

rem ============================================================
rem  들리는 강의노트 실행: Core(8000) + Backend(8080) + Frontend(5173)
rem  "실행.bat check" 라고 치면 필요한 프로그램이 있는지만 확인합니다.
rem ============================================================

rem ---- 1. Python 3.11 ----
py -3.11 --version > nul 2>&1
if errorlevel 1 goto NO_PYTHON

rem ---- 2. Node.js ----
where node > nul 2>&1
if errorlevel 1 goto NO_NODE

rem ---- 3. JDK 17 (JAVA_HOME이 17이 아니면 기본 설치 폴더에서 찾음) ----
set "JDK17="
if defined JAVA_HOME if exist "%JAVA_HOME%\release" findstr /r /c:"JAVA_VERSION=.17\." "%JAVA_HOME%\release" > nul 2>&1 && set "JDK17=%JAVA_HOME%"
if not defined JDK17 for /d %%d in ("%ProgramFiles%\Eclipse Adoptium\jdk-17*") do set "JDK17=%%d"
if not defined JDK17 for /d %%d in ("%ProgramFiles%\Java\jdk-17*") do set "JDK17=%%d"
if not defined JDK17 goto NO_JAVA
set "JAVA_HOME=%JDK17%"

echo Python :
py -3.11 --version
echo Node   :
node --version
echo JDK 17 : %JAVA_HOME%
if /i "%~1"=="check" goto END

rem ---- 4. 처음 실행할 때만: 필요한 라이브러리 설치 ----
py -3.11 -m poetry --version > nul 2>&1
if errorlevel 1 py -3.11 -m pip install --user --quiet poetry
if not exist "core\.venv" (
  echo [Core] 처음 실행: 라이브러리를 설치합니다. 1~2분 걸립니다...
  pushd core
  py -3.11 -m poetry install
  popd
)
if not exist "frontend\node_modules" (
  echo [Frontend] 처음 실행: 라이브러리를 설치합니다. 1~2분 걸립니다...
  pushd frontend
  call npm ci
  popd
)

rem ---- 5. 서버 3개를 각각 새 창에서 켜기 (창을 닫으면 그 서버가 꺼집니다) ----
start "Core 8000" /d "%~dp0core" cmd /k py -3.11 -m poetry run uvicorn app.main:app --host 127.0.0.1 --port 8000
start "Backend 8080" /d "%~dp0backend" cmd /k .\gradlew.bat bootRun
start "Frontend 5173" /d "%~dp0frontend" cmd /k npm run dev

echo.
echo 서버 3개를 켜는 중입니다. 처음에는 Backend가 준비되는 데 1~2분 걸릴 수 있습니다.
echo 30초 뒤에 브라우저를 엽니다: http://localhost:5173/
timeout /t 30 > nul
start "" http://localhost:5173/
goto END

:NO_PYTHON
echo [안내] Python 3.11이 없습니다. python.org 에서 3.11 버전을 설치한 뒤 다시 실행하세요.
echo        이미 다른 버전의 Python이 있다면 터미널에서: py install 3.11
goto END

:NO_NODE
echo [안내] Node.js가 없습니다. nodejs.org 에서 22 LTS 버전을 설치한 뒤 다시 실행하세요.
goto END

:NO_JAVA
echo [안내] JDK 17을 찾지 못했습니다. 아래 명령으로 설치한 뒤 다시 실행하세요.
echo        winget install EclipseAdoptium.Temurin.17.JDK
goto END

:END
pause
