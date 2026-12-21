<#
.SYNOPSIS
    Remove a inicializacao automatica do Jarvis no Windows.

.DESCRIPTION
    Apaga apenas o atalho "Jarvis Local Assistant.lnk" da pasta
    Inicializar (shell:startup) do seu usuario. NAO apaga o projeto,
    o ambiente virtual, suas configuracoes (.env) nem a memoria do
    Jarvis (data\jarvis_memory.db) - para remover tudo, apague a pasta
    do projeto manualmente depois.

    Rodar de novo e seguro: se o atalho ja nao existir, apenas avisa.
#>
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'

$ShortcutName = 'Jarvis Local Assistant.lnk'
$StartupDir = [Environment]::GetFolderPath('Startup')
$ShortcutPath = Join-Path $StartupDir $ShortcutName

if (Test-Path $ShortcutPath) {
    Remove-Item $ShortcutPath -Force
    Write-Host "[Jarvis] Inicializacao automatica removida: $ShortcutPath" -ForegroundColor Cyan
    Write-Host 'O Jarvis nao vai mais iniciar sozinho ao ligar/logar no Windows.'
} else {
    Write-Host '[Jarvis] Nenhum atalho de inicializacao encontrado; nada a remover.' -ForegroundColor Cyan
}

Write-Host ''
Write-Host 'O projeto, suas configuracoes e a memoria do Jarvis foram mantidos.'
Write-Host 'Para voltar a iniciar com o Windows, rode instalar_jarvis.bat de novo.'
Write-Host 'Para iniciar manualmente quando quiser: iniciar_jarvis.bat'
