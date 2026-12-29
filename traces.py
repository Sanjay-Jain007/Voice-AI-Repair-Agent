"""Capture two real LangSmith SDK runs. Sharing is explicit and only uses mock fixtures."""

import argparse
import os
import time
from langsmith import Client, tracing_context
from psycopg.errors import UniqueViolation
from demo import simulate, collision, export


def snapshot(run):
    return {
        "id": str(run.id),
        "name": run.name,
        "started": str(run.start_time),
        "ended": str(run.end_time),
        "inputs": run.inputs,
        "outputs": run.outputs,
        "error": run.error,
        "children": [snapshot(c) for c in run.child_runs],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--share", action="store_true", help="Upload and make two synthetic traces public"
    )
    args = ap.parse_args()
    if args.share and not os.environ.get("LANGSMITH_API_KEY"):
        ap.error("Set LANGSMITH_API_KEY in your local shell first.")
    runs = []
    client = Client() if args.share else None
    with tracing_context(
        enabled=True if args.share else "local", client=client, project_name="repair-dispatch-mock"
    ):
        simulate(langsmith_extra={"on_end": runs.append})
        try:
            collision(langsmith_extra={"on_end": runs.append})
        except UniqueViolation as exc:
            export(
                "collision.json",
                {"expected_failure": True, "sqlstate": exc.sqlstate, "error": str(exc)},
            )
        else:
            raise AssertionError("Collision did not fail")
    if len(runs) != 2 or runs[0].error or not runs[1].error:
        raise RuntimeError("Unexpected trace status. Inspect the runs before sharing.")
    links = {}
    for label, run in zip(["success", "failure"], runs):
        export(label + "_trace.json", snapshot(run))
        print(label, run.id, len(run.child_runs), "child runs")
    if client:
        client.flush()
        for label, run in zip(["success", "failure"], runs):
            for attempt in range(8):
                try:
                    client.read_run(run.id)
                    break
                except Exception:
                    if attempt == 7:
                        raise
                    time.sleep(2)
            links[label] = client.share_run(run.id)
            print(label, links[label])
            export("links.json", links)


if __name__ == "__main__":
    main()
