@echo off
REM Weekday 16:30 ET: settle the TradingAgents memory log (outcomes vs
REM benchmark + LLM reflections for future debates), then grade the shadow
REM track record (1/5/20 trading days vs S&P 500).
REM Registered in Task Scheduler as AI-Desk-ScoreShadows-1630.
cd /d C:\Users\Danis Akoto\OneDrive\Documents\AI-trading\ai-cio-trading-ops
if errorlevel 1 exit /b 2
set TA_PY=C:\Users\Danis Akoto\OneDrive\Documents\AI-trading\TradingAgents\.venv\Scripts\python.exe
set TRADINGAGENTS_VENV_PYTHON=%TA_PY%
if not exist outputs mkdir outputs
"%TA_PY%" -c "import tradingagents" >nul 2>&1
if errorlevel 1 (
  echo FATAL: %TA_PY% cannot import tradingagents; research stages fail closed.>>outputs\settle-memory.log
  exit /b 2
)
"%TA_PY%" scripts\wf_adapter.py --task settle-memory --launcher score_shadow.bat --python "%TA_PY%" --script scripts\settle_memory.py --contract generic --no-require-artifact --strict-run-id>>outputs\settle-memory.log 2>&1
set SETTLE_RC=%ERRORLEVEL%
".venv\Scripts\python.exe" scripts\wf_adapter.py --task shadow-scoring --launcher score_shadow.bat --python ".venv\Scripts\python.exe" --script scripts\score_shadow.py --contract shadow-scoring --no-require-artifact --strict-run-id>>outputs\score-shadow.log 2>&1
set SCORE_RC=%ERRORLEVEL%
if not "%SETTLE_RC%"=="0" exit /b %SETTLE_RC%
exit /b %SCORE_RC%
