"""Mock-only call workflow. SQL owns reservations. The model cannot write to a database."""

from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from language import answer, extractor, parse_local

MENU = "Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule."
ASK = "Please give the appliance problem, nearby landmark and preferred time. / समस्या, पहचान की जगह और समय बताएं।"


class Call(TypedDict, total=False):
    visit: int
    key: str | None
    reply: str
    question: str
    transcript: list
    details: dict
    source: str | None
    reason: str
    status: str
    urgent: bool
    stop: bool
    human: bool
    blocked: bool


def build(store):
    chain = extractor()
    sql = store.run

    def calling(s):
        blocked = sql(
            "SELECT do_not_call FROM customers JOIN visits ON customer=customers.id WHERE visits.id=%s",
            s["visit"],
        ).fetchone()[0]
        if blocked:
            return dict(
                blocked=True, transcript=[], status="suppressed", reason="Already opted out"
            )
        key = s["key"]
        flags = parse_local(key or "")
        messages = [MENU, key if key is not None else "[no answer]"]
        reason = ""
        if flags.stop:
            reason = "Do not call request"
            messages.append("We will stop calling. Your booking is unchanged.")
        elif flags.urgent:
            reason = "Urgent appliance issue"
            messages.append("I am flagging this for immediate human review.")
        elif key == "1":
            messages.append("Thank you for confirming.")
        elif key == "2":
            messages.append("I will cancel the visit.")
        elif key == "3":
            messages.append("Let's check a different slot.")
        elif key is None:
            reason = "No answer"
        else:
            reason = "Invalid selection"
            messages.append("That choice is invalid. Your slot stays on hold.")
        return dict(transcript=messages, reason=reason, stop=flags.stop, urgent=flags.urgent)

    def detail(s):
        msg = s["transcript"] + [ASK, s["reply"]]
        text = s["reply"]
        q = s.get("question", "")
        if not q and ("?" in text or text.lower().startswith(("how much", "what is"))):
            q = text
        if q and q != text:
            msg.append(q)
        flags = parse_local(text + " " + q)
        try:
            d = chain.invoke({"text": text}).model_dump()
        except Exception:
            d = parse_local(text).model_dump()
            d["unclear"] = True
        stop, urgent = flags.stop or d["stop"], flags.urgent or d["urgent"]
        source, reason = None, ""
        if urgent:
            reason = "Urgent appliance issue"
        elif stop:
            reason = "Do not call request"
        elif d["absent"] or flags.absent:
            reason = "Customer unavailable after confirmation"
        elif q:
            try:
                source, response = answer(q)
            except Exception:
                source, response = None, "I cannot verify that answer. I'll flag it for review."
            msg.append(response)
            if not source:
                reason = "Question outside approved FAQ"
        if not reason and (
            flags.unclear or d["unclear"] or not all(d[k] for k in ("problem", "landmark", "slot"))
        ):
            reason = "Unclear or missing visit details"
        return dict(
            details=d, reason=reason, transcript=msg, urgent=urgent, stop=stop, source=source
        )

    def handoff(s):
        msg = s["transcript"].copy()
        if s.get("stop") and s["key"] in ("1", "3"):
            msg.append("We will stop calling you.")
        if s.get("urgent"):
            msg.append("Escalating immediately to a human. Routine dispatch is on hold.")
        elif not s.get("stop") and s["key"] is not None:
            msg.append("Your original booking is held for review.")
        return dict(status="review", human=True, transcript=msg)

    def decide(s):
        v = s["visit"]
        if s.get("reason"):
            return {"status": "review"}
        tech, slot = sql(
            "SELECT technician,slot FROM schedule WHERE visit=%s FOR UPDATE", v
        ).fetchone()
        if s["key"] == "2":
            sql("DELETE FROM schedule WHERE visit=%s", v)
            return dict(
                status="cancelled",
                reason="Customer cancelled",
                transcript=s["transcript"] + ["Visit cancelled."],
            )
        requested = s["details"]["slot"]
        if requested == slot:
            if s["key"] == "3":
                return dict(status="review", reason="Same time requested for reschedule")
            return dict(
                status="confirmed",
                reason="Requested time matches reservation",
                transcript=s["transcript"] + ["Visit confirmed for " + slot + "."],
            )
        available = sql(
            """SELECT id FROM technicians t WHERE NOT EXISTS
            (SELECT 1 FROM schedule WHERE day=CURRENT_DATE+1 AND technician=t.id AND slot=%s)
            ORDER BY id FOR UPDATE OF t SKIP LOCKED LIMIT 1""",
            requested,
        ).fetchone()
        if not available:
            return dict(
                status="review",
                reason="Requested slot full",
                transcript=s["transcript"] + ["That slot is full."],
            )
        sql("UPDATE schedule SET technician=%s,slot=%s WHERE visit=%s", available[0], requested, v)
        return dict(
            status="moved",
            reason="Requested time available",
            transcript=s["transcript"] + ["Visit moved to " + requested + "."],
        )

    def save(s):
        v = s["visit"]
        if s.get("stop"):
            sql(
                "UPDATE customers SET do_not_call=TRUE WHERE id=(SELECT customer FROM visits WHERE id=%s)",
                v,
            )
        sql("UPDATE visits SET status=%s,reason=%s WHERE id=%s", s["status"], s["reason"], v)
        for field in ["key", "reply", "question"]:
            value = s.get(field)
            if value or field == "key" or (field == "reply" and s["key"] in ("1", "3")):
                sql(
                    "INSERT INTO call_responses(visit,kind,response) VALUES (%s,%s,%s)",
                    v,
                    field,
                    value or "[no answer]",
                )
        return {"human": bool(s.get("human"))}

    graph = StateGraph(Call)
    for name, fn in [
        ("calling", calling),
        ("detail", detail),
        ("decision", decide),
        ("handoff", handoff),
        ("save", save),
    ]:
        graph.add_node(name, fn)
    graph.add_edge(START, "calling")

    def route(s):
        if s.get("blocked"):
            return END
        return "detail" if s["key"] in ("1", "3") and not s["reason"] else "decision"

    graph.add_conditional_edges("calling", route, ["detail", "decision", END])
    graph.add_edge("detail", "decision")
    graph.add_conditional_edges(
        "decision", lambda s: "handoff" if s["status"] == "review" else "save", ["handoff", "save"]
    )
    graph.add_edge("handoff", "save")
    graph.add_edge("save", END)
    return graph.compile()


def invoke(store, graph, row):
    visit, key, reply, question = row
    with store.pg.transaction():
        # A day lock serialises planning in this small, single-dispatcher simulation.
        store.run("SELECT pg_advisory_xact_lock(90123)")
        result = graph.invoke(dict(visit=visit, key=key, reply=reply, question=question))
    if not result.get("blocked"):
        store.calls.insert_one(dict(result))
    return result


def fill(store, initial):
    """Only backfill released reservations. Unused capacity was never offered."""
    with store.pg.transaction():
        store.run("SELECT pg_advisory_xact_lock(90123)")
        occupied = {(t, h) for t, h, *_ in store.schedule()}
        for t, h, *_ in initial:
            if (t, h) in occupied:
                continue
            row = store.run("""SELECT customer FROM waiting_list WHERE state='waiting'
                            ORDER BY rank LIMIT 1 FOR UPDATE SKIP LOCKED""").fetchone()
            if not row:
                break
            customer = row[0]
            store.run("UPDATE waiting_list SET state='reserved' WHERE customer=%s", customer)
            store.run(
                "INSERT INTO visits VALUES (%s,%s,'reserved','First waiting customer for released slot')",
                customer,
                customer,
            )
            store.run("INSERT INTO schedule VALUES (CURRENT_DATE+1,%s,%s,%s)", t, h, customer)
            occupied.add((t, h))
