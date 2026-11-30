@echo off
REM ============================================================
REM  Weekday 09:45 ET autonomous paper run (AI-CIO desk).
REM  Registered in Task Scheduler as: AI-CIO-AutoTrade-0945
REM
REM  The orchestrator runs stages 1-9 as named agents: reconcile, guard
REM  exits, research (dry run), screen, zones, bars, then one fail-closed
REM  decision written to outputs\orchestrator\<run_id>\decision.json.
REM  09:45 is RESEARCH ONLY: no order placement invocation is allowed here;
REM  orders are decided in the 10:20 / intraday runs on a proceed verdict.
REM
REM  Everything logged to outputs\auto-trade.log.
REM  Paper only. Never trades live brokers.
REM ============================================================
cd /d C:\Users\Danis Akoto\OneDrive\Documents\AI-trading\ai-cio-trading-ops
if errorlevel 1 exit /b 2
set TA_PY=C:\Users\Danis Akoto\OneDrive\Documents\AI-trading\TradingAgents\.venv\Scripts\python.exe
REM Every TradingAgents-dependent stage must use this exact interpreter.
set TRADINGAGENTS_VENV_PYTHON=%TA_PY%
set LOG=outputs\auto-trade.log
if not exist outputs mkdir outputs
"%TA_PY%" -c "import tradingagents" >nul 2>&1
if errorlevel 1 (
  echo FATAL: %TA_PY% cannot import tradingagents; research stages fail closed.>>%LOG%
  exit /b 2
)
echo.>>%LOG%
echo ==================================================>>%LOG%
echo === auto trade run started %DATE% %TIME% ===>>%LOG%
"%TA_PY%" -c "import json,pathlib,datetime,zoneinfo; p=pathlib.Path('outputs/auto-trade-run.json'); d=json.loads(p.read_text()) if p.exists() else {}; d['started_at']=datetime.datetime.now(zoneinfo.ZoneInfo('America/New_York')).isoformat(); d['status']='started'; p.write_text(json.dumps(d))"

REM Stages 1-9 now run inside the orchestrator as named agents. It records
REM one immutable decision.json per run and never places an order at 09:45.
"%TA_PY%" scripts\wf_adapter.py --task research --launcher auto_trade_weekday.bat --python "%TA_PY%" --script scripts\desk_orchestrator.py --arg --slot --arg 0945 --contract research --no-require-artifact --strict-run-id>>%LOG% 2>&1
set ORCH_RC=%ERRORLEVEL%

echo === auto trade run finished %DATE% %TIME% ===>>%LOG%
"%TA_PY%" -c "import json,pathlib,datetime,zoneinfo; p=pathlib.Path('outputs/auto-trade-run.json'); d=json.loads(p.read_text()) if p.exists() else {}; d['finished_at']=datetime.datetime.now(zoneinfo.ZoneInfo('America/New_York')).isoformat(); d['status']=('finished' if %ORCH_RC%==0 else 'failed'); p.write_text(json.dumps(d))"
".venv\Scripts\python.exe" scripts\run_summary.py>>%LOG% 2>&1
set SUMMARY_RC=%ERRORLEVEL%
if not "%ORCH_RC%"=="0" exit /b %ORCH_RC%
exit /b %SUMMARY_RC%
