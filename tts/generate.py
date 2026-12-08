"""Typecast로 앱 음성 클립을 만든다. GitHub Actions에서 TYPECAST_API_KEY 비밀값으로 실행."""
import hashlib, json, os, sys, time, urllib.request, urllib.error

API = "https://api.typecast.ai"
KEY = os.environ.get("TYPECAST_API_KEY", "").strip()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TTS = os.path.join(ROOT, "tts")
AUD = os.path.join(ROOT, "audio")


def call(method, path, body=None):
    req = urllib.request.Request(API + path, method=method, headers={"X-API-KEY": KEY, "Content-Type": "application/json"},
                                 data=json.dumps(body).encode() if body is not None else None)
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:300]
            if e.code in (429, 500, 502, 503) and attempt < 4:
                time.sleep(3 * (attempt + 1)); continue
            raise SystemExit(f"Typecast {method} {path} -> {e.code}: {msg}")


def main():
    if not KEY:
        raise SystemExit("TYPECAST_API_KEY 비밀값이 없습니다. 저장소 Settings > Secrets and variables > Actions에 등록하세요.")
    cfg = json.load(open(os.path.join(TTS, "config.json"), encoding="utf-8"))
    vpath = os.path.join(TTS, "voices.json")
    if not os.path.exists(vpath):
        data = json.loads(call("GET", f"/v3/voices?model={cfg['model']}"))
        json.dump(data, open(vpath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("voices.json 저장")
    voices = cfg.get("voices") or ([{"key": "default", "voice_id": cfg["voice_id"]}] if cfg.get("voice_id") else [])
    if not voices:
        print("config.json에 목소리가 없어 목소리 목록만 저장했습니다."); return
    lines = json.load(open(os.path.join(TTS, "lines.json"), encoding="utf-8"))
    total = 0
    for vo in voices:
        d = os.path.join(AUD, vo["key"])
        os.makedirs(d, exist_ok=True)
        mpath = os.path.join(d, "manifest.json")
        man = json.load(open(mpath, encoding="utf-8")) if os.path.exists(mpath) else {"ids": [], "hash": {}}
        for ln in lines:
            h = hashlib.sha1(json.dumps([ln["text"], ln["emotion"], vo["voice_id"], cfg["model"], cfg.get("tempo", 1)], ensure_ascii=False).encode()).hexdigest()[:12]
            out = os.path.join(d, ln["id"] + ".mp3")
            if man["hash"].get(ln["id"]) == h and os.path.exists(out):
                continue
            body = {"voice_id": vo["voice_id"], "text": ln["text"], "model": cfg["model"], "language": cfg.get("language", "kor"),
                    "output": {"audio_format": "mp3", "audio_tempo": cfg.get("tempo", 1), "target_lufs": -14}}
            if cfg["model"] in ("ssfm-v30", "ssfm-v31"):
                body["prompt"] = {"emotion_type": "preset", "emotion_preset": ln["emotion"], "emotion_intensity": 1.3 if ln["emotion"] != "normal" else 1}
            audio = call("POST", "/v1/text-to-speech", body)
            open(out, "wb").write(audio)
            man["hash"][ln["id"]] = h
            total += 1
            print("ok", vo["key"], ln["id"])
            if total % 25 == 0:  # 중간 저장: 취소돼도 만든 만큼은 남도록
                man["ids"] = sorted(i for i in man["hash"] if os.path.exists(os.path.join(d, i + ".mp3")))
                json.dump(man, open(mpath, "w", encoding="utf-8"), ensure_ascii=False)
        man["ids"] = sorted(i for i in man["hash"] if os.path.exists(os.path.join(d, i + ".mp3")))
        json.dump(man, open(mpath, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"새로 만든 클립 {total}개")

if __name__ == "__main__":
    main()
