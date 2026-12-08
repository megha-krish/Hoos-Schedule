"""Minimal model clients (standard library only) with a disk cache.

TTS_BACKEND=gemini (needs GEMINI_API_KEY) or ollama (needs a local Ollama server).
TTS_MODEL overrides the model name.
"""
import hashlib
import json
import os
import time
import urllib.error
import urllib.request

DEFAULT_MODEL = {"gemini": "gemini-3.8-flash", "ollama": "llama3.1:8b"}


def _post(url, body, headers):
    req = urllib.request.Request(url, json.dumps(body).encode(),
                                 {"Content-Type": "application/json", **headers})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as err:
            if err.code not in (429, 500, 503) or attempt == 5:
                raise RuntimeError(f"model call failed: {err.code} {err.read().decode()[:300]}")
            time.sleep(10 * (attempt + 1))   # free tiers rate-limit; wait and retry


def make_llm(backend=None, model=None, cache_dir=".llm_cache"):
    backend = backend or os.environ.get("TTS_BACKEND", "gemini")
    if backend not in DEFAULT_MODEL:
        raise ValueError(f"unknown backend {backend!r}")
    model = model or os.environ.get("TTS_MODEL", DEFAULT_MODEL[backend])

    def call(prompt, attempt=0):
        key = hashlib.sha256(f"{backend}|{model}|{attempt}|{prompt}".encode()).hexdigest()
        path = os.path.join(cache_dir, key + ".txt")
        if os.path.exists(path):
            with open(path) as f:
                return f.read()
        if backend == "gemini":
            data = _post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0}},
                {"x-goog-api-key": os.environ["GEMINI_API_KEY"]})
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts)
        else:
            data = _post("http://localhost:11434/api/generate",
                         {"model": model, "prompt": prompt, "stream": False,
                          "options": {"temperature": 0}}, {})
            text = data["response"]
        os.makedirs(cache_dir, exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
        return text

    call.name = f"{backend}:{model}"
    return call
