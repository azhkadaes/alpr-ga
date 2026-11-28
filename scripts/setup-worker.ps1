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
# Pinned model weights; an existing file is kept, so a handover copy works without Hugging Face access.
# The vehicle repository is private: log in with `hf auth login` or set HF_TOKEN.
& $workerPython -c @'
import shutil, sys
from pathlib import Path
from huggingface_hub import hf_hub_download
for repo, name, revision, target in [
    ('azhkadaes/alpr-oikn-vehicle', 'best.pt', '881ca04493cac8acf855d4512adfb94a7861ad78', 'models/vehicle/best.pt'),
    ('morsetechlab/yolov11-license-plate-detection', 'license-plate-finetune-v1s.pt',
     '251a30d7daedca065f56e04b0af04052c907c68f', 'models/plate/best.pt'),
]:
    path = Path(sys.argv[1]) / target
    if path.exists():
        print('kept', path)
        continue
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(hf_hub_download(repo, name, revision=revision), path)
    print('downloaded', path)
'@ $projectRoot
if ($LASTEXITCODE -ne 0) { throw 'Model download failed' }
$env:PYTHONPATH = Join-Path $projectRoot 'apps\backend'
& $workerPython -m app.worker.gpu_check
if ($LASTEXITCODE -ne 0) { throw 'Both GPU engines must pass the runtime check' }
