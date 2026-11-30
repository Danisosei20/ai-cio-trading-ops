@echo off
REM Weekday 10:30 ET day-trade session (after the opening range forms):
REM   1) daytrade_scout - opening range + VWAP + zone confluence setups
REM   2) paper_auto --day-trade - LLM judges the setups through every gate
REM      (desk cross-check + regime + zones), places day-trade entries tagged
REM      for the 15:45 flatten, and posts the buy rationale to Slack.
REM Registered in Task Scheduler as AI-Desk-DayTrade-1030.
cd /d C:\Users\Danis Akoto\OneDrive\Documents\AI-trading\ai-cio-trading-ops
if errorlevel 1 exit /b 2
set TA_PY=C:\Users\Danis Akoto\OneDrive\Documents\AI-trading\TradingAgents\.venv\Scripts\python.exe
set TRADINGAGENTS_VENV_PYTHON=%TA_PY%
if not exist outputs mkdir outputs
"%TA_PY%" -c "import tradingagents" >nul 2>&1
if errorlevel 1 (
  echo FATAL: %TA_PY% cannot import tradingagents; research stages fail closed.>>outputs\daytrade.log
  exit /b 2
)
echo.>>outputs\daytrade.log
echo === daytrade session %DATE% %TIME% ===>>outputs\daytrade.log
"%TA_PY%" scripts\wf_adapter.py --task scanner --launcher daytrade_1030.bat --python "%TA_PY%" --script scripts\daytrade_scout.py --contract scanner --no-require-artifact --strict-run-id>>outputs\daytrade.log 2>&1
set SCOUT_RC=%ERRORLEVEL%
"%TA_PY%" scripts\wf_adapter.py --task judge --launcher daytrade_1030.bat --python "%TA_PY%" --script scripts\tradingagents_paper_auto.py --arg --day-trade --arg --quick-model --arg nvidia/nemotron-3.5-lightning-30b-a3b --arg --deep-model --arg nvidia/nemotron-3.5-lightning-30b-a3b --arg --max-notional --arg 2000 --contract judge --timeout 3600 --no-require-artifact --strict-run-id>>outputs\daytrade.log 2>&1
set JUDGE_RC=%ERRORLEVEL%
echo === daytrade session done rc=%SCOUT_RC%/%JUDGE_RC% %DATE% %TIME% ===>>outputs\daytrade.log
if not "%SCOUT_RC%"=="0" exit /b %SCOUT_RC%
exit /b %JUDGE_RC%
