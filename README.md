\# CI/CD Observability Service



LLM-powered pipeline failure triage service that reduces mean-time-to-diagnose

from 45 minutes of manual log reading to under 200ms intelligent classification.



\## Architecture



\- \*\*Event streaming over polling\*\* — CI/CD system pushes failure events via webhook

&#x20; achieving sub-second detection vs polling which adds N seconds of delay

\- \*\*LLM triage\*\* — Gemini classifies failures into categories with root cause and fix

\- \*\*Mock/Live flag\*\* — service stays operational even when AI API quota is exhausted

\- \*\*SQLite persistence\*\* — stores all events and triage results for trend analysis



\## Tech Stack



\- Python 3.10+

\- FastAPI + uvicorn

\- Google Gemini API (google-genai)

\- aiosqlite + SQLite

\- httpx (simulator)



\## Setup



```bash

python -m venv venv

venv\\Scripts\\activate        # Windows

source venv/bin/activate     # Linux/Mac



pip install fastapi uvicorn google-genai aiosqlite httpx



\# Set your Gemini API key

set GEMINI\_API\_KEY=your-key-here      # Windows CMD

$env:GEMINI\_API\_KEY="your-key-here"   # PowerShell



\# Run the service

uvicorn main:app --reload --port 8000



\# In a second terminal, run the simulator

python simulator.py

```



\## Endpoints



| Method | Endpoint | Description |

|--------|----------|-------------|

| POST | /pipeline/event | Receive pipeline event, triage if failed |

| GET | /dashboard | Recent failures with triage results |

| GET | /stats | Aggregate stats including avg triage time |

| GET | /health | Health check |



\## Failure Categories



| Category | Description |

|----------|-------------|

| test\_failure | Actual code logic is broken |

| infra\_failure | Server, disk, memory issues |

| flaky\_test | Non-deterministic test |

| config\_error | Missing env var or config |

| dependency | External package broken |

| timeout | Step took too long |



\## Key Design Decisions



\- \*\*Webhooks over polling\*\* — zero detection delay, no wasted API calls

\- \*\*Structured AI output\*\* — prompt enforces JSON with strict categories,

&#x20; enabling filtering, alerting, and trend analysis

\- \*\*Mock/live separation\*\* — `MOCK\_MODE = True` in triage.py for development;

&#x20; flip to False when Gemini quota is available

\- \*\*Conditional triage\*\* — only failed events hit the LLM, not

&#x20; started/passed/cancelled, avoiding wasted quota

