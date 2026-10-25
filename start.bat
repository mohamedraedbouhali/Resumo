@echo off
rem Double-click to start Resumo, then use the page that opens in your browser.
cd /d "%~dp0"
if not exist "frontend\dist\index.html" (
  echo Building the React frontend (first run only)...
  pushd frontend
  if not exist "node_modules" call npm install
  call npm run build
  popd
)
python -m backend
pause
