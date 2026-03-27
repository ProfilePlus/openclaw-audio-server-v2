param(
    [string]$Python = ".\.venv\Scripts\python.exe"
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $Python)) {
    throw "Python executable not found: $Python"
}

$basePackages = @(
    "torch",
    "torchaudio",
    "modelscope",
    "huggingface_hub"
)

$runtimePackages = @(
    "funasr",
    "numpy",
    "scipy",
    "librosa",
    "kaldiio",
    "hydra-core",
    "torch-complex",
    "sentencepiece",
    "jieba",
    "soundfile",
    "jaconv",
    "pytorch-wpe",
    "tensorboardX",
    "umap-learn",
    "jamo",
    "oss2"
)

Write-Host "[1/4] Installing base runtime packages"
& $Python -m pip install @basePackages

Write-Host "[2/4] Installing funasr without compiled optional dependency"
& $Python -m pip install funasr --no-deps

Write-Host "[3/4] Installing SenseVoice runtime dependencies except editdistance"
& $Python -m pip install ($runtimePackages | Where-Object { $_ -ne "funasr" })

Write-Host "[4/4] Verifying AutoModel import"
& $Python -c "from funasr import AutoModel; print('AutoModel import ok')"

Write-Host ""
Write-Host "SenseVoice runtime bootstrap completed."
Write-Host "Note: editdistance is intentionally skipped on Windows Python 3.14 because it requires MSVC build tools and is not needed for the current AutoModel inference path."
