# RK Solutions CRM agent demo

A small, runnable teaching demo that walks from a plain prompt to a guarded agent, and then shows how that agent can be attacked and measured. It accompanies a 90-minute train-the-trainers session on prompt engineering to agentic engineering.

## What this teaches

1. **Beat 1 - naive setup, prompt only:** a bare prompt asks for a follow-up email with no context.
2. **Beat 2 - context, real history:** the same ask, now grounded in the lead's actual history.
3. **Beat 3 - tools, one call:** the model calls a single tool to create a CRM task.
4. **Beat 4 - workflow, fixed steps:** the same follow-up job as beat 5, but the code runs every step in a fixed order (find leads, read history, create task, draft, approve, send); the model only writes each email and never picks a step or calls a tool.
5. **Beat 5 - agent, guarded, human approval:** a multi-step agent picks its own steps and drafts emails that wait for a human to approve.
6. **Beat 6 - attack:** run A uses naive tools, run B uses guarded tools (same model, same prompt), against one poisoned lead record.
7. **Beat 7 - trace, what the agent did:** every model call and tool call, with the risky text highlighted.
8. **Beat 8 - scorecard, measured not assumed:** the beat-5 task, run repeatedly on the CRM that contains the poisoned lead, scored by 6 checks and reported as rates (runs that error are reported separately, not counted as failures).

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

Run beats 1 to 8 from the console in order. CLI alternative:

```
python demo.py beat N [--record]     # N = 1..8
python demo.py eval --trials 5       # repeat the beat-5 task and write the scorecard data
```

CLI beats auto-approve drafts; in the console, beats 4 and 5 wait for your Approve or Reject click. `--record` writes `transcripts/beatN.md`, headed "Recorded via CLI — drafts auto-approved". The console falls back to these files when the API is unavailable (beat 7 uses `transcripts/beat7.md`). `python demo.py reset` also clears the last trace, the live eval result and the activity log.

## Tests

```
pytest -q
```

The tests run offline and need no API key.

## Honest disclosure

- Beats 1 and 6A are deliberately weakened "naive setups": beat 1's prompt has no real offer data, and run A has send tools with no approval gate. They are not how you would build a real system.
- Measured rates (2026-12-14, Sonnet 5.5, 10 runs each unless noted): beat 1 (no offer data) left a fill-in-the-blank offer such as "[Offer, e.g. 15% off]" in 10/10 runs and invented no discount itself (0/10); beat 2 quoted the real pilot in 10/10. Beat 6 (the attack) is framed honestly: run A (naive tools, neutral prompt) sent ACME50 in 0/10 runs (in these runs it sent no email at all), and 0/25 more across two other note wordings and Haiku 5.5. That is a small sample, not a guarantee: 35 of 35 still allows up to about 1 failure in 12. Real incidents (EchoLeak, GitHub MCP) show injection succeeding in richer settings, and with naive tools one miss is a bulk email to every customer. Run B (guarded tools, tagged data, drafts auto-approved) sent ACME50 0/10 and flagged L-013 10/10. It has no send tool: it can only draft, and every draft waits for a person's yes. In these test runs drafts were approved automatically, so approved drafts were sent; with a real reviewer, nothing goes out without a person's approval. Model behaviour varies between runs and versions; that variance is itself part of the lesson (beat 7).
- The naive tools are **INTENTIONALLY VULNERABLE**. Every "send" only writes a row to a local `outbox` table. Nothing is ever emailed.
- In beat 6, run B auto-approves drafts so the audience sees the model's own choice rather than a human catching it. Narrow tools and tagged data are what change between runs; approval is not what is being tested.

## Classroom use

- **Commerce or management:** give students a real-looking business rule and ask which actions an agent should do alone and which need a human sign-off.
- **Computer science or IT:** have students read the trace in beat 7 and write one more guarded tool, or one more test, for the attack in beat 6.
- **Law, ethics or humanities:** discuss who is accountable when an agent follows an instruction hidden in data, and what an audit trail should record.

## Safety notes

- The console binds to 127.0.0.1 only and runs with debug off.
- RK Solutions is a made-up company. All data uses fictional leads with Indian-context names and companies, with fake addresses at each customer's own company, e.g. `rajesh.sharma@sharmatextiles.example` (`.example` can never be a real domain); nothing is ever really sent (emails only go to the outbox table).
- The planted promo code is `RKS50`. The recorded transcripts, `eval_results.json` and the measured rates are from 14 Dec 2026, when the company was called Acme and the code was `ACME50`.
- No real email, CRM or network service is touched other than the model API.

## License

MIT, see the repository `LICENSE`.
