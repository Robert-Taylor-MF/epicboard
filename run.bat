@echo off
echo ========================================================
echo EPICBOARD - GERENCIADOR DE TAREFAS GAMIFICADO
echo Inicializando Servidor de Producao (Waitress)...
echo ========================================================

cd /d "%~dp0"

IF NOT EXIST "venv" (
    echo [!] Ambiente Virtual nao encontrado. Instalando...
    python -m venv venv
    call venv\Scripts\activate.bat
    pip install -r requirements.txt
    python manage.py makemigrations core
    python manage.py migrate
) ELSE (
    call venv\Scripts\activate.bat
)

echo Preparando arquivos estaticos...
python manage.py collectstatic --noinput

echo Servidor ativo em http://localhost:8000
start http://localhost:8000

echo Pressione CTRL+C para desligar o servidor.
waitress-serve --port=8000 setup.wsgi:application
pause
