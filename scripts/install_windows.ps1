<#
.SYNOPSIS
    Instala o Jarvis Local Assistant no Windows e configura a
    inicializacao automatica ao fazer logon.

.DESCRIPTION
    - Verifica se o Python 3.11+ esta instalado (via "py" ou "python").
    - Cria o ambiente virtual .venv (se ainda nao existir).
    - Instala as dependencias de requirements.txt dentro do .venv.
    - Cria o arquivo .env a partir de .env.example (sem sobrescrever
      um .env existente) e config\commands.yaml a partir do exemplo.
    - Cria um atalho na pasta Inicializar do Windows (shell:startup)
      apontando para o pythonw.exe do .venv + main.py, para o Jarvis
      subir sozinho, sem janela de terminal, ao ligar/logar.

    Nao exige administrador, nao baixa executaveis de terceiros e nao
    mexe no registro: a inicializacao automatica e apenas um atalho na
    pasta Inicializar do seu usuario. Rodar de novo e seguro
    (idempotente): nao duplica o atalho nem apaga configuracoes.

    Para remover a inicializacao automatica, rode desinstalar_jarvis.bat.

.PARAMETER StartNow
    Inicia o Jarvis imediatamente ao final da instalacao.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\install_windows.ps1
    powershell -ExecutionPolicy Bypass -File scripts\install_windows.ps1 -StartNow
#>
[CmdletBinding()]
param(
    [switch]$StartNow
)

$ErrorActionPreference = 'Stop'

# Raiz do projeto = pasta pai de scripts\
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$VenvDir = Join-Path $ProjectRoot '.venv'
$VenvPython = Join-Path $VenvDir 'Scripts\python.exe'
$VenvPythonw = Join-Path $VenvDir 'Scripts\pythonw.exe'
$Requirements = Join-Path $ProjectRoot 'requirements.txt'
$MainPy = Join-Path $ProjectRoot 'main.py'
$ShortcutName = 'Jarvis Local Assistant.lnk'

function Write-Step($Message) {
    Write-Host "[Jarvis] $Message" -ForegroundColor Cyan
}

function Find-Python {
    # Prefere o lancador oficial "py" (instalado junto com o Python
    # do python.org); cai para "python" no PATH se ele nao existir.
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        return @{ Exe = $py.Source; Args = @('-3') }
    }
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python) {
        return @{ Exe = $python.Source; Args = @() }
    }
    return $null
}

Write-Step "Instalando o Jarvis em: $ProjectRoot"

# --- 1. Verificar o Python -------------------------------------------------
$pythonCmd = Find-Python
if (-not $pythonCmd) {
    Write-Host ''
    Write-Host 'Python nao encontrado neste computador.' -ForegroundColor Red
    Write-Host 'Instale o Python 3.11 ou mais novo em https://www.python.org/downloads/'
    Write-Host 'Na instalacao, marque a opcao "Add python.exe to PATH".'
    Write-Host 'Depois rode este instalador de novo.'
    exit 1
}

$versionText = & $pythonCmd.Exe @($pythonCmd.Args + @('--version')) 2>&1
Write-Step "Python encontrado: $versionText"
if ($versionText -match 'Python (\d+)\.(\d+)') {
    $major = [int]$Matches[1]
    $minor = [int]$Matches[2]
    if ($major -lt 3 -or ($major -eq 3 -and $minor -lt 11)) {
        Write-Host "O Jarvis precisa do Python 3.11 ou mais novo (encontrado: $versionText)." -ForegroundColor Red
        Write-Host 'Atualize em https://www.python.org/downloads/ e rode o instalador de novo.'
        exit 1
    }
}

# --- 2. Ambiente virtual ---------------------------------------------------
if (Test-Path $VenvPython) {
    Write-Step 'Ambiente virtual .venv ja existe, mantendo o atual.'
} else {
    Write-Step 'Criando ambiente virtual .venv...'
    & $pythonCmd.Exe @($pythonCmd.Args + @('-m', 'venv', $VenvDir))
    if ($LASTEXITCODE -ne 0) {
        Write-Host 'Falha ao criar o ambiente virtual.' -ForegroundColor Red
        exit 1
    }
}

# --- 3. Dependencias -------------------------------------------------------
Write-Step 'Instalando dependencias (requirements.txt)...'
& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install -r $Requirements
if ($LASTEXITCODE -ne 0) {
    Write-Host 'Falha ao instalar as dependencias. Verifique sua conexao e tente de novo.' -ForegroundColor Red
    exit 1
}

# --- 4. Arquivos de configuracao (sem sobrescrever) ------------------------
$EnvFile = Join-Path $ProjectRoot '.env'
$EnvExample = Join-Path $ProjectRoot '.env.example'
if (Test-Path $EnvFile) {
    Write-Step 'Arquivo .env ja existe, mantendo suas configuracoes.'
} elseif (Test-Path $EnvExample) {
    Copy-Item $EnvExample $EnvFile
    Write-Step 'Arquivo .env criado a partir de .env.example.'
}

$CommandsFile = Join-Path $ProjectRoot 'config\commands.yaml'
$CommandsExample = Join-Path $ProjectRoot 'config\commands.example.yaml'
if (Test-Path $CommandsFile) {
    Write-Step 'config\commands.yaml ja existe, mantendo o atual.'
} elseif (Test-Path $CommandsExample) {
    Copy-Item $CommandsExample $CommandsFile
    Write-Step 'config\commands.yaml criado a partir do exemplo.'
}

# Pastas usadas em tempo de execucao (memoria e logs)
New-Item -ItemType Directory -Force -Path (Join-Path $ProjectRoot 'data') | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $ProjectRoot 'logs') | Out-Null

# --- 5. Atalho na pasta Inicializar (inicia junto com o Windows) -----------
# shell:startup do usuario atual; nao exige administrador.
$StartupDir = [Environment]::GetFolderPath('Startup')
$ShortcutPath = Join-Path $StartupDir $ShortcutName

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($ShortcutPath)
# pythonw.exe = Python sem janela de terminal (modo silencioso).
$shortcut.TargetPath = $VenvPythonw
$shortcut.Arguments = '"' + $MainPy + '"'
$shortcut.WorkingDirectory = $ProjectRoot
$shortcut.Description = 'Jarvis Local Assistant - assistente de voz local'
$shortcut.Save()

Write-Step "Inicializacao automatica configurada: $ShortcutPath"
Write-Host ''
Write-Host 'Pronto, senhor. O Jarvis vai iniciar sozinho ao ligar/logar no Windows,' -ForegroundColor Green
Write-Host 'sem janela de terminal, e ficar ouvindo seus comandos (wake word: jarvis).'
Write-Host ''
Write-Host 'Para iniciar agora sem reiniciar:  iniciar_jarvis.bat'
Write-Host 'Para ver o que ele registrou:     logs\jarvis.log'
Write-Host 'Para remover a inicializacao:     desinstalar_jarvis.bat'

if ($StartNow) {
    Write-Step 'Iniciando o Jarvis agora...'
    Start-Process -FilePath $VenvPythonw -ArgumentList ('"' + $MainPy + '"') -WorkingDirectory $ProjectRoot
}
