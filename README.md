# Dispatch AI Assistant

A central dispatch receives delay messages from carriers (WhatsApp groups, e-mail) in free text, with typos, in Czech, Slovak or English.
This project turns such a message into structured data, finds the affected route and prepares notifications for customers (SMS) and depots (e-mail).

**AI is used only to understand the message text.** Finding the route, recalculating ETAs, deciding who to notify and when to involve the dispatcher is plain, deterministic Python.

> ⚠️ **The free Gemini API is used only because it is free and all data in this repository is fictional.**
> On the free tier the provider may use submitted data to improve its models. With real company data (driver messages, plates, names, phone numbers) a paid API, a company cloud deployment (Azure OpenAI, Vertex AI, Bedrock) or a local model would be used instead.

## Example

Message from a carrier's WhatsApp group:
```
2AC1111 meskam 20 minut, zacpa na Jizni spojce
```
Output (texts are in Slovak, as they would be sent):
```
M002  OK  route=R002  (phone)
   to driver: Sú tieto zastávky doručené? | - O1002 (Martin Svoboda): ÁNO / NIE
   HOLD       SMS   +420600000002   Vaša zásielka O1002 bude doručená približne o 10:10.
```

## How it works

```
message ──► carrier known? ──no──────────────────────────────► dispatcher alert
               │ yes
               ▼
          AI extraction (Gemini → JSON → pydantic validation)
               │ fails (503 after 3 retries) ──► fallback: sender phone or regex plate → route → contacts ──► dispatcher alert
               ▼
          sender phone + date → today's route (plate in the message = cross-check; mismatch → driver + dispatcher)
          no phone (e-mail) → plate + date → today's route
               ▼
          remaining stops (scanner status + stops confirmed in the message)
               ▼
          new ETA = planned arrival + delay + buffer (standard 10 / XL 30 / dropbox 3 / depot 30 min)
               ▼
          SMS to customers, e-mail to depots
          questionable stops → HOLD + question to the driver
          accident / missing data → dispatcher alert
```

| File | Role |
|---|---|
| `src/llm.py` | the only place that calls the LLM; structured JSON output, retry on 429/500/503 |
| `src/extraction.py` | `Incident` model (plate, delay, problem type, delivered stops) + prompt v2 |
| `src/routing.py` | carrier, route by plate or by sender phone, remaining stops, ETA with buffers, notifications, driver question, region check |
| `src/pipeline.py` | whole flow for one message, status codes, dispatcher alerts |
| `src/baseline_regex.py` | the same extraction without AI (baseline for comparison, fallback during outages) |
| `src/data_utils.py` | the only place that reads data (CSV now, database later) |
| `eval/evaluate.py` | compares regex and AI against a hand-written answer key |
| `data/` | fictional carriers, depots, customers, orders, routes, stops, carrier messages |

## Results

Hand-written answer key, 4 fields per message (plate, delay, problem type, delivered stops).

| Test set | Messages | Regex | AI |
|---|---|---|---|
| dev (prompt and regex were tuned on it) | 12 | 95.8 % | 100 % |
| **holdout (written later, never used for tuning)** | 12 | **64.6 %** | **95.8 %** |

On messages it was not written for, regex loses 31 points; AI loses 4.
Model: `gemini-3.5-flash-lite` – same quality as the larger model on this task, faster and less overloaded.
Details, limitations and how to reproduce: [EXPERIMENTS.md](EXPERIMENTS.md).

## Design decisions

- **AI only where needed.** Cheap checks run before the AI call (unknown carrier → no AI call, no data sent out).
- **Route by sender, not only by plate.** WhatsApp / Telegram messages carry the sender's phone; sender phone + date → today's route, so drivers don't have to write the plate. A plate in the message is a cross-check: if it does not match the route, nothing is sent and the driver and the dispatcher are asked. E-mails from a carrier's dispatch still need the plate.
- **Remaining stops by scanner status, not by planned time** – a delayed driver may not have delivered the 09:00 stop at 09:30.
- **Questionable stop** (planned time passed, still pending, not confirmed in the message): the notification is held and the driver is asked about all such stops in one message. No answer → no notification – a late delay message is worse than none.
- **Human in the loop.** When the flow cannot continue (unknown carrier, missing plate, route not found, plate not matching the sender's route, unknown delay, AI unavailable) or an accident is reported, the dispatcher gets an alert: channel, original text, reason and the contacts to inform (or the carrier's routes for the day).
- **Nothing is sent automatically from the regex fallback** – regex is much less reliable on real messages (64.6 %).
- **Swappable parts.** LLM only in `llm.py`, data only in `data_utils.py`.
- **Dedicated vehicles and regions.** Each delivery type (standard / XL / dropbox) has its own vehicle; a carrier delivers only in its region (checked by `find_region_errors`).

## Message format for carriers

Free text works, but this format reduces errors and false notifications:
```
PLATE – delay X min – reason – delivered stops
2AC 1111 – 30 min – traffic D1 – delivered up to 5
```
A range ("delivered up to 5", "first 4 stops done") is understood by the AI and expanded to the individual stops (holdout messages M015 and M023 were extracted correctly).
Full guide for carriers and dispatchers: [docs/carrier_message_guide.md](docs/carrier_message_guide.md).

## Reality vs. this project

| Area | In a company | Here |
|---|---|---|
| LLM | paid API / Azure OpenAI / Vertex AI / local model | free Gemini API |
| Input | dispatch mailbox, WhatsApp Business API | CSV file with messages |
| Data | real messages and contacts (GDPR) | fictional, realistic |
| Notifications | sent via e-mail / SMS gateway | printed to the console |
| Storage | database (PostgreSQL) with a change log | CSV files |
| Secrets | cloud key vault | `.env` (not in the repository) |

## Deployment – how it would run in production

| Part | Now | Production |
|---|---|---|
| Where it runs | laptop, started by hand | cloud (Azure or Google Cloud), code deployed from GitHub |
| Message input | `carrier_messages.csv` | shared dispatch mailbox (Microsoft 365 / Gmail API), WhatsApp Business API |
| Data | CSV | PostgreSQL |
| API keys | `.env` | key vault (e.g. Azure Key Vault) |
| Notifications | console output | e-mail, SMS gateway |

## Run it

```
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
copy .env.example .env             # then put your GEMINI_API_KEY into .env
python src/pipeline.py             # process the sample messages
python src/pipeline.py holdout     # process the holdout messages
python src/pipeline.py --no-ai     # simulate an AI outage
python eval/evaluate.py dev        # evaluation on the dev set
python eval/evaluate.py holdout    # evaluation on the holdout set
```

## Status and roadmap

**Stage 1 – done:** data model, routing logic with tests, LLM extraction with validation, pipeline with dispatcher alerts, regex baseline, evaluation on dev and holdout sets.

**Planned:**
- prompt v3: filter casual chat messages (`message_type`), clearer `OTHER` vs. `UNKNOWN`
- notice to customers when the delay is unknown; dispatcher workflow for breakdowns (reload to another vehicle or reschedule)
- the same flow built in n8n for comparison
- RAG over internal dispatch rules, agent with tools, Streamlit UI
- PostgreSQL with a change log, pytest, CI (GitHub Actions)
