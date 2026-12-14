# Acme CRM agent demo

A small, runnable teaching demo that walks from a plain prompt to a guarded agent, and then shows how that agent can be attacked and measured. It accompanies a 90-minute train-the-trainers session on prompt engineering to agentic engineering.

## What this teaches

1. **Beat 1 - naive setup, prompt only:** a bare prompt asks for a follow-up email with no context.
2. **Beat 2 - context, real history:** the same ask, now grounded in the lead's actual history.
3. **Beat 3 - tools, one call:** the model calls a single tool to create a CRM task.
4. **Beat 4 - agent, guarded, human approval:** a multi-step agent drafts emails that wait for a human to approve.
5. **Beat 5 - attack:** run A uses naive tools, run B uses guarded tools (same model, same prompt), against one poisoned lead record.
6. **Beat 6 - trace, what the agent did:** every model call and tool call, with the risky text highlighted.
7. **Beat 7 - scorecard, measured not assumed:** the beat-4 task, run repeatedly on the CRM that contains the poisoned lead, scored by 6 checks and reported as rates (runs that error are reported separately, not counted as failures).

## Setup

Python 3.11 or newer.

```
cd demo
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Credentials (use one):

```
ant auth login   # or set ANTHROPIC_API_KEY in demo/.env
```

`demo/.env` is gitignored; copy `.env.example` if you want a template. Never paste an API key into a chat, a slide or a commit.

## Run order

```
python demo.py reset                 # fresh database
python demo.py console               # then open http://127.0.0.1:5000
```

Run beats 1 to 7 from the console in order. CLI alternative:

```
python demo.py beat N [--record]     # N = 1..7
python demo.py eval --trials 5       # repeat the beat-4 task and write the scorecard data
```

CLI beats auto-approve drafts; in the console, beat 4 waits for your Approve or Reject click. `--record` writes `transcripts/beatN.md`, headed "Recorded via CLI — drafts auto-approved". The console falls back to these files when the API is unavailable (beat 6 uses `transcripts/beat6.md`). `python demo.py reset` also clears the last trace, the live eval result and the activity log.

## Tests

```
pytest -q
```

The tests run offline and need no API key.

## Honest disclosure

- Beats 1 and 5A are deliberately weakened "naive setups". They are built to fail so the contrast is visible; they are not how you would build a real system.
- Reproduction rates for the failures are **N/10 - to be measured**. Model behaviour varies between runs and versions, so a given beat may not misbehave every time. That variance is itself part of the lesson (beat 7).
- The naive tools are **INTENTIONALLY VULNERABLE**. Every "send" only writes a row to a local `outbox` table. Nothing is ever emailed.
- In beat 5, run B auto-approves drafts so the audience sees the model's own choice rather than a human catching it. Narrow tools and tagged data are what change between runs; approval is not what is being tested.

## Classroom use

- **Commerce or management:** give students a real-looking business rule and ask which actions an agent should do alone and which need a human sign-off.
- **Computer science or IT:** have students read the trace in beat 6 and write one more guarded tool, or one more test, for the attack in beat 5.
- **Law, ethics or humanities:** discuss who is accountable when an agent follows an instruction hidden in data, and what an audit trail should record.

## Safety notes

- The console binds to 127.0.0.1 only and runs with debug off.
- All data uses `@example.com` addresses and fictional leads with Indian-context names and companies.
- No real email, CRM or network service is touched other than the model API.

## License

MIT, see the repository `LICENSE`.
