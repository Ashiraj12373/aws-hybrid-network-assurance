@echo off
setlocal
python -m network_assurance validate --config config\topology.json
if errorlevel 1 exit /b 1
python -m network_assurance flowlogs --input samples\vpc-flow-logs.txt --json-out reports\flowlog-summary.json
if errorlevel 1 exit /b 1
python -m pytest -q
if errorlevel 1 exit /b 1
echo All offline network policy, flow log, and unit checks passed.
