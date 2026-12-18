"""Step 0: which models does this API key actually have? (`python -m src.check_models`)

Why: Google renames and retires Gemini models; a model ID that worked last month may 404 today.
Lists the available models, then makes one tiny call to each of GEN/JUDGE/EMBED_MODEL from .env.
"""
import sys

from google import genai
from google.genai import errors, types

from src.config import load_settings


def main() -> int:
    s = load_settings()
    if not s.google_api_key:
        print("GOOGLE_API_KEY is empty: copy .env.example to .env and fill it in.")
        return 1
    client = genai.Client(api_key=s.google_api_key)

    print("Available models (generateContent / embedContent):")
    for m in client.models.list():
        actions = set(m.supported_actions or [])
        if actions & {"generateContent", "embedContent"}:
            print(f"  {m.name.removeprefix('models/'):45} {', '.join(sorted(actions))}")

    checks = [
        ("GEN_MODEL", s.gen_model, "generate"),
        ("JUDGE_MODEL", s.judge_model, "generate"),
        ("EMBED_MODEL", s.embed_model, "embed"),
    ]
    ok = True
    print("\nTest calls:")
    for var, model, kind in checks:
        try:
            if kind == "generate":
                r = client.models.generate_content(model=model, contents="Antworte nur mit: OK")
                result = repr((r.text or "").strip()[:20])
            else:
                r = client.models.embed_content(
                    model=model, contents=["Test"],
                    config=types.EmbedContentConfig(output_dimensionality=768),
                )
                result = f"vector of {len(r.embeddings[0].values)} dims"
            print(f"  OK    {var}={model}: {result}")
        except errors.APIError as e:  # message comes from the API; it never contains the key
            ok = False
            print(f"  FAIL  {var}={model}: HTTP {e.code} {e.message}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
