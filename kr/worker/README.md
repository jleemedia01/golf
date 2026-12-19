# 골프장 홀 정보 수집 워커 — PC 준비 방법

워커 PC 여러 대가 골프장 홈페이지를 열어 홀마다 파·핸디캡·거리를 읽고 저장소에 올립니다. PC끼리 같은 골프장을 두 번 맡지 않게 자동으로 나눠 맡습니다. 결과가 올라오면 GitHub가 앱 데이터를 자동으로 다시 만듭니다(`kr-build` 작업).

## 한 번만 준비 (PC마다)

1. **Git** 설치: https://git-scm.com (설치할 때 Git Credential Manager 포함 — 기본값)
2. **Python 3** 설치: https://www.python.org (설치 화면에서 "Add python.exe to PATH" 체크). 그다음 `pip install pillow` (큰 그림 줄이기용, 없어도 동작)
3. **Claude Code** 설치: PowerShell에서 `irm https://claude.ai/install.ps1 | iex` → `claude` 실행 → 로그인(대표님 Claude 계정)
4. 저장소 받기:
   ```
   cd C:\
   git clone https://github.com/jleemedia01/golf.git golfkong
   cd golfkong
   git config user.name "JLEE04"
   git config user.email "worker@jleemedia.co.kr"
   ```
   처음 push 할 때 GitHub 로그인 창이 뜨면 jleemedia01 계정으로 로그인합니다.

## 실행

```
cd C:\golfkong
powershell -ExecutionPolicy Bypass -File kr\worker\run.ps1 JLEE04
```

- 끝에 붙인 이름(JLEE04, SERVER …)이 PC 이름입니다. PC마다 다르게.
- 5곳씩 묶어서 처리하고, 묶음마다 Claude를 새로 시작합니다. 창을 닫으면 멈추고, 다시 실행하면 이어서 합니다(맡아 둔 곳부터).
- 사용량 한도에 걸리면 30분 쉬고 다시 시작합니다. 같은 계정을 여러 PC가 나눠 쓰므로 한도에 빨리 닿을 수 있습니다.
- 기록은 `kr\worker\logs\` 에 남습니다.

## 진행 상황 보기

```
python kr/worker/w.py status
```

- `kr/worker/results/<id>.json` — 골프장별 결과 (ok / no-site / no-info / not-golf / review)
- `kr/data/manual/w-<id>.json` — 수집한 홀 정보 (앱 데이터의 원본)
- review 로 넘어간 곳은 사람이 홈페이지를 보고 확인해 주세요.

## 규칙 요약 (자세한 건 WORKER.md)

- 파·핸디캡·거리 숫자만 가져오고, 홈페이지의 공략 문구·코스 그림은 복사하지 않음
- 로그인·예약·결제 페이지에는 아무것도 입력하지 않음
- 맡은 지 12시간 넘게 결과가 없는 골프장은 다른 PC가 다시 맡음
