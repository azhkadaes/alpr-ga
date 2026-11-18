param([string]$Python = "python")
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$workerPython = Join-Path $projectRoot '.venv-worker\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $workerPython)) {
    & $Python -m venv (Join-Path $projectRoot '.venv-worker')
    if ($LASTEXITCODE -ne 0) { throw 'Worker environment creation failed' }
}
$env:PIP_CACHE_DIR = Join-Path $projectRoot 'data\pip-cache'
& $workerPython -m pip install torch==2.6.0 torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cu124
if ($LASTEXITCODE -ne 0) { throw 'Torch GPU installation failed' }
& $workerPython -m pip install paddlepaddle-gpu==3.3.1 --index-url https://www.paddlepaddle.org.cn/packages/stable/cu118/
if ($LASTEXITCODE -ne 0) { throw 'Paddle GPU installation failed' }
& $workerPython -m pip install -r (Join-Path $projectRoot 'apps\backend\requirements-worker.txt')
if ($LASTEXITCODE -ne 0) { throw 'Worker dependency installation failed' }
& $workerPython -m pip install 'idna>=3.18'
if ($LASTEXITCODE -ne 0) { throw 'Worker dependency reconciliation failed' }
& $workerPython -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Worker dependencies are inconsistent' }
$env:PYTHONPATH = Join-Path $projectRoot 'apps\backend'
& $workerPython -m app.worker.gpu_check
if ($LASTEXITCODE -ne 0) { throw 'Both GPU engines must pass the runtime check' }
