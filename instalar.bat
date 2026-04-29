@echo off
:: Script de Instalação do Sistema "A Forja TI"
:: Esse script automatiza a instalação e configuração segura do ambiente.

echo ====================================================================
echo                   EPICBOARD - INSTALADOR DO SISTEMA
echo ====================================================================
echo.

:: 1. Verificar instalação do Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERRO] O Python nao foi encontrado no seu computador.
    echo Por favor, instale o Python 3.10 ou superior e marque a opcao 
    echo "Add Python to PATH" durante a instalacao.
    pause
    exit /b
)

cd /d "%~dp0"

:: 2. Criar ambiente virtual
if not exist "venv" (
    echo [+] Criando Ambiente Virtual (Python venv)...
    python -m venv venv
) else (
    echo [*] Ambiente Virtual ja existente. Pulando criacao...
)

:: 3. Ativar e instalar dependências
echo [+] Atualizando ferramentas e instalando dependencias...
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt

:: 4. Configurar arquivo .env e Segurança
if not exist ".env" (
    echo [+] Gerando arquivo de configuracao seguro (.env)...
    
    :: Usar python para gerar uma SECRET_KEY segura
    python -c "import secrets; print(f'SECRET_KEY={secrets.token_urlsafe(50)}\nDEBUG=False\nALLOWED_HOSTS=127.0.0.1,localhost')" > .env
    
    echo [*] Arquivo .env gerado com sucesso com uma Chave Secreta unica.
) else (
    echo [*] Arquivo .env ja existente. Mantendo configuracoes atuais.
)

:: 5. Executar Migrações do Banco de Dados
echo [+] Preparando e aplicando Migracoes do Banco de Dados...
python manage.py makemigrations core
python manage.py migrate

:: 6. Coletar Arquivos Estáticos
echo [+] Coletando arquivos estaticos do sistema...
python manage.py collectstatic --noinput

echo.
echo ====================================================================
echo INSTALACAO CONCLUIDA COM SUCESSO!
echo Para iniciar o sistema, basta executar o arquivo: run.bat
echo ====================================================================
echo.
pause
