# 나만의 쇼츠 편집기 - 윈도우 설치 스크립트 (무료 도구만, 이미 깔린 건 건너뜀)
# 실행: PowerShell에서  powershell -ExecutionPolicy Bypass -File install_windows.ps1

function Has($cmd) { return [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }
function WingetInstall($id, $cmd) {
    if (Has $cmd) { Write-Host "[건너뜀] $cmd 이미 설치됨" }
    else {
        Write-Host "[설치] $id"
        winget install -e --id $id --accept-source-agreements --accept-package-agreements
    }
}

WingetInstall "Python.Python.3.12" "python"
WingetInstall "Gyan.FFmpeg" "ffmpeg"
WingetInstall "Ollama.Ollama" "ollama"

# 방금 깐 프로그램이 바로 잡히도록 PATH 새로 읽기
$env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User")

python -m pip install --upgrade pip
python -m pip install edge-tts faster-whisper pillow

Write-Host "[모델] qwen3:8b 받는 중 (약 5GB)"
ollama pull qwen3:8b

Write-Host "`n===== 버전 확인 ====="
python --version
ffmpeg -version | Select-Object -First 1
python -m pip show edge-tts faster-whisper pillow | Select-String "^(Name|Version)"
ollama --version
ollama list
