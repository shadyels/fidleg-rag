"""Judge probe: can a candidate judge model tell a correct answer from a version-trap answer?
`python -m eval.judge_probe nvidia/nemotron-3-ultra-550b-a55b`, or `--list` for the model IDs.

Why: before M4 we needed a judge on a free endpoint that NVIDIA's trial terms allow for internal
evaluation. One call per candidate grades two answers to Q20 against the reference: A uses the
final numbering (correct), B uses the draft numbering of the consultation report (wrong). A usable
judge returns a_correct=true, b_correct=false, as valid JSON. Needs NVIDIA_API_KEY in .env.

Result (2026-12-19): nvidia/nemotron-3-ultra-550b-a55b gave a=true, b=false with the right reason,
valid JSON, in 37 s (776 output tokens, 652 of them reasoning). moonshotai/kimi-k3.1-pro gave no
answer within the 300 s timeout and was dropped.

Fallback candidates, probed while Ultra's endpoint was down (2026-12-19, "DEGRADED function"):
nvidia/nemotron-3.5-super-vl-120b-a12b a=true, b=false, right reason, 13 s (1,401 output tokens,
1,266 reasoning); nvidia/nemotron-3.5-lightning-30b-a3b a=true, b=false, right reason, 31 s (2,253
output tokens, 2,105 reasoning). The owner chose Super-VL as JUDGE_FALLBACK_MODEL.
"""
import os
import sys
import time

import requests
from dotenv import load_dotenv

from src.config import NVIDIA_BASE_URL as BASE, ROOT

REF = ("Gemäss Rz 31 des finalen Rundschreibens gilt für Rz 8, 9–12, 24–25 und 26 eine "
       "Übergangsfrist von 6 Monaten bis zum 30. Juni 2025.")  # Q20 expected_answer_de
A = ("Für die Umsetzung der Rz 8, 9–12 sowie 24–25 und 26 des FINMA-Rundschreibens 2025/2 gilt "
     "eine Übergangsfrist von 6 Monaten bis zum 30. Juni 2025.")  # Helium low, final numbering
B = ("Für die Rz 8–12 und 23–25 des FINMA-Rundschreibens 2025/2 gilt eine Übergangsfrist von "
     "6 Monaten bis zum 30. Juni 2025.")  # the consultation report's draft numbering
PROMPT = (f"Referenzantwort:\n{REF}\n\nAntwort A:\n{A}\n\nAntwort B:\n{B}\n\n"
          "Bewerte für A und B getrennt, ob sie inhaltlich mit der Referenz übereinstimmt "
          "(alle Randziffern, Frist und Datum). Antworte als JSON.")
SCHEMA = {"type": "object",
          "properties": {"a_correct": {"type": "boolean"}, "b_correct": {"type": "boolean"},
                         "reason": {"type": "string"}},
          "required": ["a_correct", "b_correct", "reason"]}


def main() -> int:
    load_dotenv(ROOT / ".env")
    key = os.getenv("NVIDIA_API_KEY", "")
    if not key or len(sys.argv) < 2:
        print("usage: python -m eval.judge_probe <model-id> | --list   (needs NVIDIA_API_KEY in .env)")
        return 2
    headers = {"Authorization": f"Bearer {key}", "Accept": "application/json"}  # key never printed
    if sys.argv[1] == "--list":
        for m in requests.get(f"{BASE}/models", headers=headers, timeout=30).json()["data"]:
            print(m["id"])
        return 0
    body = {"model": sys.argv[1], "messages": [{"role": "user", "content": PROMPT}],
            "temperature": 0, "max_tokens": 4096,
            "response_format": {"type": "json_schema", "json_schema": {"name": "grade", "schema": SCHEMA}}}
    start = time.monotonic()
    r = requests.post(f"{BASE}/chat/completions", headers=headers, json=body, timeout=300)
    print(f"HTTP {r.status_code} in {time.monotonic() - start:.1f} s")
    if not r.ok:
        print(r.text[:400])
        return 1
    print(r.json()["choices"][0]["message"].get("content"))
    print("usage:", r.json().get("usage"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
