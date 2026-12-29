import json
import os
from pathlib import Path
from langsmith import traceable, trace
from agent import build, invoke, fill
from storage import Store, ROOT

CASES = json.loads((ROOT / "cases.json").read_text(encoding="utf8"))
OUT = ROOT / "results"


def export(name, obj):
    OUT.mkdir(exist_ok=True)
    (OUT / name).write_text(
        json.dumps(obj, ensure_ascii=False, indent=2, default=str), encoding="utf8"
    )


@traceable(name="Repair | tomorrow dispatch")
def simulate():
    store = Store()
    try:
        initial = store.schedule()
        graph = build(store)
        results = []
        for row in CASES:
            with trace(
                "Mock visit " + str(row[0]), inputs={"visit": row[0], "choice": row[1]}
            ) as span:
                result = invoke(store, graph, row)
                span.end(outputs={"status": result["status"], "reason": result["reason"]})
            results.append(result)
            print(row[0], result["status"], result["reason"])
        fill(store, initial)
        final = store.schedule()
        handoffs = list(
            store.calls.find(
                {"human": True}, {"_id": 0, "visit": 1, "reason": 1, "urgent": 1}
            ).sort("visit", 1)
        )
        doc = store.calls.find_one({"visit": 6}, {"_id": 0})
        report = dict(
            schema=store.name,
            day=store.run("SELECT CURRENT_DATE+1").fetchone()[0],
            postgres=store.run("SHOW server_version").fetchone()[0],
            mongodb=store.mongo.server_info()["version"],
            mode="model" if os.getenv("USE_LLM") == "1" else "offline",
            initial=initial,
            calls=results,
            schedule=final,
            handoffs=handoffs,
            example=doc,
            waiting=store.run("SELECT * FROM waiting_list ORDER BY rank").fetchall(),
            sql_responses=store.run(
                "SELECT visit,kind,response FROM call_responses ORDER BY id"
            ).fetchall(),
        )
        export("run.json", report)
        print("Schema and Mongo database:", store.name)
        for line in final:
            print(*line)
        print("MongoDB review queue:", handoffs)
        return {"visits": len(final), "reviews": len(handoffs)}
    finally:
        store.close()


@traceable(name="Repair | duplicate slot rejection")
def collision():
    """Deliberately try moving visit 10 into visit 1's occupied slot. SQL must reject it."""
    store = Store()
    try:
        with store.pg.transaction():
            store.run("UPDATE schedule SET technician='A',slot='09:00' WHERE visit=10")
    finally:
        store.close()


if __name__ == "__main__":
    import argparse
    from psycopg.errors import UniqueViolation

    parser = argparse.ArgumentParser()
    parser.add_argument("--collision", action="store_true")
    args = parser.parse_args()
    if args.collision:
        try:
            collision()
        except UniqueViolation as exc:
            print("Expected rejection:", exc)
            export(
                "collision.json",
                {"expected_failure": True, "sqlstate": exc.sqlstate, "error": str(exc)},
            )
        else:
            raise AssertionError("A duplicate booking was accepted")
    else:
        simulate()
