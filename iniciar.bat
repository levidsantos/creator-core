@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Criando o ambiente Python...
    python -m venv .venv || goto erro
)
rem Reinstala somente quando o requirements.txt mudar.
fc /b requirements.txt ".venv\instalado.txt" >nul 2>&1
if errorlevel 1 (
    echo Instalando dependencias. Precisa de internet...
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto erro
    copy /y requirements.txt ".venv\instalado.txt" >nul
)
".venv\Scripts\python.exe" -m streamlit run app\main.py
if errorlevel 1 goto erro
exit /b 0
:erro
echo.
echo Algo deu errado. Copie a mensagem acima para pedir ajuda.
pause
