# Closira AI

Closira is a small Python support demo built around one clinic SOP file and a deterministic conversation flow. It handles the same five cases the assignment checks, but the implementation stays plain and testable:

1. **In-SOP FAQ answering** — answers are grounded only in `sop_data.json`
2. **Out-of-scope handling** — unknown topics are acknowledged and escalated
3. **Escalation triggers** — medical, complaint, angry, and pricing-negotiation cases hand off to a human
4. **Lead qualification** — structured questions collect business details
5. **Conversation summary** — a clean end-of-session summary is produced

The default mode is offline and rule-based so the transcripts stay reproducible. If you want live model responses, set `LLM_MODE=openai` and provide `GROQ_API_KEY` in `.env`. The code uses OpenAI's Python client with Groq's OpenAI-compatible base URL.

## Setup

```powershell
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Edit `.env` and set your API key if you want OpenAI-backed responses:

```env
GROQ_API_KEY=your_key_here
OPENAI_BASE_URL=https://api.groq.com/openai/v1
OPENAI_MODEL=gpt-4o-mini
LLM_MODE=openai
```

If you leave `LLM_MODE=rule-based`, the workflow uses the built-in SOP logic and does not call an API.

## Run

```powershell
.\venv\Scripts\python run_tests.py
.\venv\Scripts\python chat.py
```

`run_tests.py` generates the five required transcripts in `test_transcripts/` and should finish with `Tests passed: 5/5`.

## Files

- `closira_workflow.py` - workflow, FAQ matching, escalation, and summary logic
- `chat.py` - Tkinter chat window with a terminal fallback
- `run_tests.py` - generates the five sample transcripts and checks the required behaviors
- `sop_data.json` - source SOP data for the clinic
- `prompt_design.md` - notes on prompt structure and safety boundaries
- `test_transcripts/` - saved transcripts for each required scenario

## Notes

- The chat entrypoint opens a Tkinter window when the standard library GUI toolkit is available.
- Answers are limited to the clinic SOP and the small set of deterministic rules in `closira_workflow.py`.
- Medical questions, explicit human requests, complaints, and pricing negotiation are escalated immediately.
- The summary is meant for a human handoff, not for an automated CRM export.
- The included tests cover the five scenarios used in this repo.

## Known trade-offs

- The rule-based mode is deliberately narrow, which keeps the behavior predictable.
- The OpenAI adapter is optional. If it is enabled, the SOP still constrains what the model should say.
- The bundled SOP is intentionally small and centered on the sample clinic use case from the brief.
