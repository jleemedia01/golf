"""녹음된 클립을 음성인식으로 다시 받아 적어 원문과 비교한다."""
import json, os, difflib, re
from faster_whisper import WhisperModel
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lines = {x["id"]: x["text"] for x in json.load(open(os.path.join(ROOT, "tts/lines.json"), encoding="utf-8"))}
cfg = json.load(open(os.path.join(ROOT, "tts/config.json"), encoding="utf-8"))
m = WhisperModel("small", device="cpu", compute_type="int8")
norm = lambda t: re.sub(r"[^가-힣a-zA-Z0-9]", "", t)
out = {}
for vo in cfg["voices"]:
    for lid, text in lines.items():
        f = os.path.join(ROOT, "audio", vo["key"], lid + ".mp3")
        if not os.path.exists(f):
            out[f"{vo['key']}/{lid}"] = {"text": text, "heard": None, "score": 0}; continue
        segs, _ = m.transcribe(f, language="ko", beam_size=1, initial_prompt="골프 앱 안내. 버디, 파, 보기, 아이언, 우드, 웨지, 홀, 미터.")
        heard = " ".join(s.text.strip() for s in segs)
        out[f"{vo['key']}/{lid}"] = {"text": text, "heard": heard, "score": round(difflib.SequenceMatcher(None, norm(text), norm(heard)).ratio(), 2)}
        print(vo["key"], lid, out[f"{vo['key']}/{lid}"]["score"], heard)
json.dump(out, open(os.path.join(ROOT, "tts/audit.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
