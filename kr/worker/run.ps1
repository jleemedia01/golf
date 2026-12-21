# 골프콩 골프장 수집 워커 실행기 (Windows PowerShell)
# 사용: 저장소 폴더에서  powershell -ExecutionPolicy Bypass -File kr\worker\run.ps1 JLEE04
param([string]$Pc = $env:COMPUTERNAME)
$ErrorActionPreference = "Continue"
$env:GK_PC = $Pc
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
Set-Location (Split-Path (Split-Path (Split-Path $MyInvocation.MyCommand.Path)))
$tools = "Read,Write,Edit,Glob,Grep,WebFetch,WebSearch,Bash(python:*),Bash(py:*)"
$prompt = "kr/worker/WORKER.md 를 읽고 그대로 따라 해. PC 이름은 $Pc 야. 맡은 골프장을 모두 처리하면 끝내."
New-Item -ItemType Directory -Force kr\worker\logs | Out-Null
while ($true) {
  git pull --rebase -q origin main
  $left = python kr/worker/w.py left $Pc 2>$null | Select-Object -Last 1
  if ("$left".Trim() -eq "0") { Write-Host "모든 골프장 처리 끝!"; break }
  $log = "kr\worker\logs\$(Get-Date -Format yyyyMMdd-HHmmss).log"
  Write-Host "$(Get-Date -Format HH:mm) 새 묶음 시작 → $log"
  claude -p $prompt --allowedTools $tools --permission-mode acceptEdits 2>&1 | Tee-Object -FilePath $log
  if ($LASTEXITCODE -ne 0) { Write-Host "Claude 실행 오류 또는 사용량 한도 — 30분 쉬고 다시"; Start-Sleep -Seconds 1800 }
  else { Start-Sleep -Seconds 20 }
}
