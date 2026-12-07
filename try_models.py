"""
Finds which Gemini models respond right now with your API key.
Put this file in the project root and run:  python try_models.py
"""

import os
import time

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

from langchain_google_genai import ChatGoogleGenerativeAI  # noqa: E402

CANDIDATES = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-flash-latest",
    "gemini-2.0-flash",
]

working = []
for name in CANDIDATES:
    start = time.time()
    try:
        llm = ChatGoogleGenerativeAI(model=name, temperature=0, timeout=30, max_retries=0)
        reply = llm.invoke("Reply with exactly one word: pong")
        content = reply.content
        if isinstance(content, list):
            content = "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in content)
        print(f"[ OK ] {name:<28} {time.time() - start:4.1f}s  -> {str(content).strip()[:20]}")
        working.append(name)
    except Exception as e:
        msg = str(e).replace("\n", " ")[:110]
        print(f"[FAIL] {name:<28} {time.time() - start:4.1f}s  -> {msg}")

print()
if working:
    print(f"Set this in .env:   GEMINI_MODEL={working[0]}")
else:
    print("No model responded. Wait a few minutes and run again, or check your key/quota "
          "at aistudio.google.com.")
