@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Criando o ambiente Python...
    python -m venv .venv || goto erro
)
if not exist ".venv\instalado.txt" (
    echo Instalando dependencias. Precisa de internet so na primeira vez...
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto erro
    echo ok> ".venv\instalado.txt"
)
".venv\Scripts\python.exe" -m streamlit run app\main.py
if errorlevel 1 goto erro
exit /b 0
:erro
echo.
echo Algo deu errado. Copie a mensagem acima para pedir ajuda.
pause
