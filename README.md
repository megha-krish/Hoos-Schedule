# Talk-to-Schedule

Python 3.10+. The core needs no packages (`pytest` for tests, `osmnx` only for walking times).

    python app.py --data data/toy --keyword        # UI with demo data, no model needed
    export GEMINI_API_KEY=...                      # free key from Google AI Studio
    python app.py                                  # UI with your data in data/real
    python -m tts.evaluate --split dev             # tune on this
    python -m tts.evaluate --split test            # run once, at the end
    python -m pytest -q

Local model instead: `export TTS_BACKEND=ollama`.

| File | What it does |
|---|---|
| tts/parser.py | model prompt and schema check |
| tts/solver.py | AC-3, MRV, forward checking, ranking |
| tts/conflicts.py | minimal conflicting rules (deletion filter) |
| tts/checker.py | independent answer key, brute force |
| tts/baselines.py, keyword_parser.py | greedy, LLM-only, keyword parser |
| tts/evaluate.py | parser and end-to-end scores |
| app.py, ui/index.html | web UI |

## Design choices to state in the paper
- A walking limit applies to classes 30 minutes apart or less. Any pair must also be walkable in its gap.
- Walking speed is 80 m/min on OpenStreetMap paths.
- "No 8 AMs" and "nothing early" mean no start before 09:00; "lunch" means 12:00-13:00.
- The greedy baseline uses the model's parsed rules, so it isolates the effect of search.
- Ranking looks at up to 20,000 valid schedules.
- Not supported: max classes per day, professor preferences, linked lecture/lab (enter a lab as its own course).

## Status
Code is tested on random problems and made-up demo data. The model calls have not been
run against a real model yet. There are no experimental results yet.
