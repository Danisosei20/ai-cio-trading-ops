@echo off
REM Friday 16:45 ET: post the week's evidence (objective vs reality, decisions,
REM gates, scorecard) to Slack. Registered as AI-Desk-WeeklyReview-1645.
cd /d C:\Users\Danis Akoto\OneDrive\Documents\AI-trading\ai-cio-trading-ops
if errorlevel 1 exit /b 2
".venv\Scripts\python.exe" scripts\wf_adapter.py --task weekly-review --launcher weekly_review.bat --python ".venv\Scripts\python.exe" --script scripts\weekly_review.py --contract weekly-review --no-require-artifact --strict-run-id>>outputs\weekly-review.log 2>&1
set RC=%ERRORLEVEL%
exit /b %RC%
