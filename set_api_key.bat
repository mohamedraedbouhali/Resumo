@echo off
rem Double-click to change the Grok / Groq API key used by Resumo (same as the API key button).
cd /d "%~dp0"
python set_api_key.py %*
echo.
pause
