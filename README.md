# golf

골프콩 — 골프 라운드 기록 앱 (GitHub Pages로 배포). 기본 코스는 올림픽CC, 선수 탭에서 전국 골프장(kr/) 선택 가능.

- `index.html` — 앱 전체
- `tts/lines.json` — 음성으로 읽을 문장 목록
- `tts/config.json` — 타입캐스트 목소리(voice_id) 설정
- `.github/workflows/tts.yml` — `tts/` 폴더가 바뀌면 타입캐스트로 `audio/` 클립을 다시 만든다 (비밀값 `TYPECAST_API_KEY` 필요)
