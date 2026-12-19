#!/usr/bin/env bash
# 골프콩 골프장 수집 워커 실행기 (Mac/Linux)
# 사용: 저장소 폴더에서  bash kr/worker/run.sh PC이름
PC="${1:-$(hostname -s)}"; export GK_PC="$PC" PYTHONIOENCODING=utf-8
cd "$(dirname "$0")/../.."
TOOLS="Read,Write,Edit,Glob,Grep,WebFetch,WebSearch,Bash(python:*),Bash(python3:*)"
PROMPT="kr/worker/WORKER.md 를 읽고 그대로 따라 해. PC 이름은 $PC 야. 맡은 골프장을 모두 처리하면 끝내."
mkdir -p kr/worker/logs
while true; do
  git pull --rebase -q origin main
  if python3 kr/worker/w.py status 2>/dev/null | grep -q "남음 0곳"; then echo "모든 골프장 처리 끝!"; break; fi
  LOG="kr/worker/logs/$(date +%Y%m%d-%H%M%S).log"; echo "$(date +%H:%M) 새 묶음 시작 → $LOG"
  if claude -p "$PROMPT" --allowedTools "$TOOLS" --permission-mode acceptEdits 2>&1 | tee "$LOG"; then sleep 20
  else echo "Claude 실행 오류 또는 사용량 한도 — 30분 쉬고 다시"; sleep 1800; fi
done
