# config/

Settings kept out of the code, so they can be changed and explained without editing Python.

| File | Contents | Added in |
|---|---|---|
| `settings.json` | Model name, input/output price per million tokens, USD to INR rate (with the date checked), `top_k` (how many KB entries to retrieve) | Step 3 |
| `synonyms.json` | Hinglish-to-English word map, e.g. "kitne din" → "how long" | Step 4 |
| `countries.json` | Optional Dubai bonus config | End, if time allows |

The API key is **not** kept here. It lives in `.env`, which is never committed.
