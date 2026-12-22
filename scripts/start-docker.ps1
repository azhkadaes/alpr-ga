# Starts Docker Desktop and the Compose stack.
# Docker Desktop leaves its AF_UNIX sockets behind when it quits. On this machine Windows then
# refuses to open or delete them (error 1920), and the next start aborts while removing them.
# WSL can still delete them, so they are cleared there before Docker Desktop starts.
param([switch]$Build)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$dockerDesktop = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'

function Test-DockerEngine {
    # Windows PowerShell turns a native command's stderr into a terminating error under 'Stop'.
    $ErrorActionPreference = 'Continue'
    docker version --format '{{.Server.Version}}' *> $null
    return $LASTEXITCODE -eq 0
}

function Clear-StaleDockerSockets {
    $socketDirs = @(
        (Join-Path $env:LOCALAPPDATA 'Docker\run'),
        (Join-Path $env:LOCALAPPDATA 'docker-secrets-engine')
    )
    $sockets = @(Get-ChildItem -LiteralPath $socketDirs -File -Force -Attributes ReparsePoint -ErrorAction SilentlyContinue)
    if ($sockets.Count -eq 0) { return }
    $env:WSL_UTF8 = '1'
    $distro = wsl --list --quiet | Where-Object { $_ -and $_ -notlike 'docker-desktop*' } | Select-Object -First 1
    if (-not $distro) { throw 'Stale Docker sockets need a WSL distribution other than docker-desktop to delete them' }
    $wslPaths = $sockets | ForEach-Object {
        '/mnt/' + $_.FullName.Substring(0, 1).ToLower() + ($_.FullName.Substring(2) -replace '\\', '/')
    }
    wsl --distribution $distro --user root -- rm -f -- @wslPaths
    if ($LASTEXITCODE -ne 0) { throw 'Deleting stale Docker sockets through WSL failed' }
    Write-Host "Cleared $($sockets.Count) stale Docker socket(s)"
}

if (-not (Test-DockerEngine)) {
    if (Get-Process 'Docker Desktop' -ErrorAction SilentlyContinue) {
        throw 'Docker Desktop is running but its engine is not reachable; quit it and run this script again'
    }
    Clear-StaleDockerSockets
    Start-Process -FilePath $dockerDesktop
    $deadline = (Get-Date).AddMinutes(4)
    while (-not (Test-DockerEngine)) {
        if ((Get-Date) -gt $deadline) { throw 'Docker engine did not start within 4 minutes' }
        Start-Sleep -Seconds 3
    }
}

$composeArgs = @('compose', '--env-file', (Join-Path $projectRoot 'docker\.env'),
    '-f', (Join-Path $projectRoot 'docker\docker-compose.yml'), 'up', '-d', '--wait')
if ($Build) { $composeArgs += '--build' }
docker @composeArgs
if ($LASTEXITCODE -ne 0) { throw 'Compose stack failed to start' }
