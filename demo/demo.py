"""CLI for the RK Solutions CRM teaching demo: reset | console | beat N [--record] | eval --trials K."""
import argparse
import sys

from acme_crm import beats, config, db, evals, llm


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="demo.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("reset")
    sub.add_parser("console")
    b = sub.add_parser("beat")
    b.add_argument("n", type=int)
    b.add_argument("--record", action="store_true")
    e = sub.add_parser("eval")
    e.add_argument("--trials", type=int, default=5)
    args = p.parse_args(argv)

    if args.cmd == "reset":
        db.reset(config.DB_PATH)
        beats.clear_run_files()
        print("CRM reset (last trace, live eval result and activity log cleared).")
    elif args.cmd == "console":
        try:
            from acme_crm.console import create_app
        except ImportError:
            print("The console is not available yet (acme_crm.console is missing).")
            return 1
        create_app().run(host="127.0.0.1", port=5000, debug=False)
    elif args.cmd == "beat":
        result = beats.run_beat(
            args.n, client=llm.get_client(), db_path=config.DB_PATH, on_output=print,
            wait_for_continue=lambda: input("Press Enter to continue…"), approve="approved",
            background_eval=False)
        print(f"\n{result.title} — {result.label}\n\n{result.output_md}\nCost: ${result.cost_usd:.4f}")
        if args.record:
            beats.TRANSCRIPTS_DIR.mkdir(exist_ok=True)
            (beats.TRANSCRIPTS_DIR / f"beat{args.n}.md").write_text(
                f"{beats.RECORD_HEADER}\n\n{beats.scrub(result.output_md)}", encoding="utf-8")
    elif args.cmd == "eval":
        results = evals.run_trials(llm.get_client(), args.trials, out_path=evals.EVAL_RESULTS_PATH)
        print(evals.format_scorecard(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
