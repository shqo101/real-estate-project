r"""
Live check of the AI assistant with the model running on THIS computer (Ollama) or the cloud key.
Usage (inside the project folder, with Ollama running):
    venv\Scripts\python tools\test_assistant_live.py
    venv\Scripts\python tools\test_assistant_live.py qwen2.5:7b      # choose a model
Copy everything it prints and send it back.
"""
import sys as _sys
_sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import json
import logging
import sys
import time
from pathlib import Path

logging.getLogger("streamlit").setLevel(logging.ERROR)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

import llm  # noqa: E402
from assistant import make_plan, run_plan, write_answer  # noqa: E402

QUESTIONS = ["وش أرخص 5 أحياء في الرياض حسب سعر المتر؟", "كم متوسط إيجار الفلل اللي فيها مسبح في جدة؟",
             "اعرض أكبر الفلل في الخبر تحت 80 ألف", "كم عدد الفلل في الدمام؟",
             "وش أغلى حي في جدة؟", "كم إيجار فلة 400 متر في حي الملقا فيها مسبح؟"]

ps = llm.providers()
if not ps:
    print("لا يوجد نموذج متاح. شغّل Ollama أولاً.")
    sys.exit(1)
want = sys.argv[1] if len(sys.argv) > 1 else None
prov = next((p for p in ps if want and p[1] == want), ps[0])
print("MODEL:", prov[2])
print("AVAILABLE:", [p[1] for p in ps])

df = pd.read_csv("data/clean.csv")
info = json.load(open("models/info.json", encoding="utf-8"))
labels = {}
flags = info["binary"]

for q in QUESTIONS:
    print("\n" + "=" * 70 + "\nQ:", q)
    t0 = time.time()
    try:
        raw, plan = make_plan(q, df, labels, flags, provider=prov)
        print("RAW PLAN :", json.dumps(raw, ensure_ascii=False))
        print("FIXED    :", json.dumps({k: v for k, v in plan.items() if k != "title"}, ensure_ascii=False, default=str))
        res, kind = run_plan(plan, df)
        print("ROWS     :", len(res), "| kind:", kind)
        if len(res):
            print(res.head(5).to_string(index=False))
            print("ANSWER   :", write_answer(q, plan, res, provider=prov))
    except Exception as e:
        print("ERROR    :", repr(e))
    print(f"TIME     : {time.time() - t0:.1f}s")
