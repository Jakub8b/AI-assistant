# Experiments

All data is fictional. Results come from small hand-written test sets, so treat the numbers as indicative, not as a benchmark.

## 1. Prompt v1 → v2 and model choice

| Version | Model | Result (12 dev messages) | Run time |
|---|---|---|---|
| v1 | gemini-3.5-flash | plate 11/12, delay 12/12, delivered stops 12/12, problem type unclear | ~13 min (server overloaded) |
| v2 | gemini-3.5-flash-lite | 12/12 in all fields | < 2 min |

- v1 returned `3BC 8901 XL` for M011 (word "XL" glued to the plate) → route lookup would fail silently.
- v2 prompt: plate without extra words, new category `UNKNOWN` for a delay with no reason given.
- The lighter model gave the same quality → rule used: the cheapest model that passes the evaluation.

## 2. Regex baseline vs. AI

Same fields, same answer key (`eval/expected_*.csv`), written by a human.

| Test set | Messages | Regex | AI |
|---|---|---|---|
| dev (prompt and regex were tuned on it) | 12 | 95.8 % | 100 % |
| **holdout (written later, never used for tuning)** | 12 | **64.6 %** | **95.8 %** |

- Regex dropped by 31 points on new messages: lowercase plates, "pul hodky", "40m", "hodku a pul", "bez zdržení", reasons not in its keyword list (turbo, tire, fuse).
- AI errors on holdout: only M019 and M022 (`UNKNOWN` instead of `OTHER`, borderline category).
- Ranges of delivered stops ("first 4 stops done", "6 stops delivered") were expanded correctly by the AI (M015, M023).
- Rule: the holdout set is not used to tune the prompt or the regex. Tuning on it would turn it into another dev set and the number would no longer show how the system handles new messages.

## 3. Availability (free tier)

- Gemini returned `503 UNAVAILABLE` several times during runs.
- `ask_llm_json` retries 3× with a pause; most 503s recovered on the next attempt.
- When all 3 attempts fail the message is marked `FAILED` and counted separately (`ai_all_%` vs. `ai_answered_%`): an outage is not an extraction error.

## 4. AI outage fallback

`python src/pipeline.py --no-ai` simulates an outage. Nothing is sent automatically; the dispatcher gets an alert with the original message.
The route is found by the sender's phone or, for e-mails, by a regex plate → the alert lists the contacts to inform. If neither works, the alert lists the carrier's routes for the day.

## 5. Route by sender phone (functional check, dev set)

Sender phone + date → today's route; the plate in the message is a cross-check.

| Message | Before | After |
|---|---|---|
| M005 – no plate in the message | `MISSING_PLATE` | route R007 found by phone → `MISSING_DELAY` (driver asked for minutes, dispatcher alerted) |
| M007 – typo "2AC 222", plan says 2AC 2222 | `ROUTE_NOT_FOUND` | `PLATE_MISMATCH` → nothing sent, driver asked to confirm, dispatcher alerted |
| other 10 messages | – | unchanged (regression check) |

Unit tests in `routing.py`: 34/34 OK (4 new for phone lookup).

## Limitations

- 24 messages in total, fictional, written by one person.
- One run per configuration (LLM output can vary between runs).
- `OTHER` vs. `UNKNOWN` boundary needs a clearer definition (prompt v3).
- No test yet for casual chat messages that mention a plate and a number.
- Phone lookup assumes one route per driver per day; several routes → no automatic choice.

## Reproduce

```
python src/routing.py              # unit tests
python eval/evaluate.py dev
python eval/evaluate.py holdout
python src/pipeline.py
python src/pipeline.py --no-ai
```
