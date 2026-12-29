# Repair visit confirmation | Sanjay Jain D

This text simulation handles ten mock calls for tomorrow in India, three technicians and a four-person waiting list. It never dials a number. Watch the separately attached walkthrough or start with [the results](RESULTS.md). See [the graph](Flow.pdf) and [the proposed platform integration](Integration.pdf).

## Run on macOS or Linux

Use Python 3.12 and a running Docker Desktop or Docker Engine with Compose v2. From the extracted repair folder, in a fresh terminal without tracing environment variables, run

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
docker compose up -d --wait
python demo.py
python -m unittest -v
python traces.py
python play.py
```

Try 3, then "Washer leaking, near Park, 4 pm" and leave the optional question blank. Technician A is already occupied at 16:00. The planner can move the visit to B and reserve A's released 09:00 for the waiting list. Each run creates a fresh demo schema and Mongo database. Use `docker compose stop` to pause the databases. Local credentials are for isolated mock use only. To use dedicated existing databases, set PG_DSN and MONGO_URI with schema/database creation rights.

## Two language modes

The default uses a deterministic LangChain RunnableLambda with a limited Hindi/English vocabulary. It makes the fixture tests repeatable without API access. To exercise actual model calls, set OPENAI_API_KEY privately in the shell, then run `USE_LLM=1 python demo.py`. MODEL overrides gpt-4o-mini. Only use mock data. This sends details and FAQ prompts to the model provider and may incur charges. Check results/run.json for the extracted fields and decisions. Keep the unit tests in offline mode.

The LangChain prompt includes the Pydantic schema. The parser validates the output before any schedule change. Failed extraction flags uncertainty. Local stop, urgency and absence checks supplement the model. The FAQ uses phrase retrieval over faq.json. In model mode a structured coverage check gates the retrieved answer. The final text is copied from the approved fact to prevent invented prices. In offline mode this is simple extractive lookup. Unmatched or ambiguous questions go to a person. The INR 299 inspection fee cannot establish total repair cost.

## Inspect both stores after the demo

```bash
SCHEMA=$(python -c 'import json; print(json.load(open("results/run.json"))["schema"])')
docker compose exec -T pg psql -U postgres -d repairs -c "SET search_path TO $SCHEMA" -f - < schedule.sql
docker compose exec -T mongo mongosh "$SCHEMA" --quiet --eval 'db.calls.findOne({visit:6})'
```

PostgreSQL owns customers, technicians, visits, responses, wait-list order and schedule. They require joins, consistency and transactions. The primary key on (day, technician, slot) stops duplicate reservations even if a writer bypasses the planner. A unique visit ID prevents two slots for one visit. Run `python demo.py --collision` to see SQLSTATE 23505. MongoDB stores a nested transcript, optional details, FAQ source and decision per call. A missed call and a bilingual conversation can have different shapes. See the PyMongo find query in demo.py for the human queue. It filters on human=true and prints the matching visits. A review row holds capacity and does not authorize dispatch.

## Trace evidence and sharing

The evidence folder contains captured offline runs. The results folder is generated and ignored by Git. The local LangSmith SDK snapshots are JSON exports, not hosted links. For hosted runs, check the mock fixtures and local paths in any traceback first. With the venv active and databases running, use `bash share_traces.sh`. It asks before publishing both runs and prompts for a key if needed. The workspace must allow public sharing. Copy both URLs from results/links.json and check them in a signed-out browser. For hosted model traces, set OPENAI_API_KEY privately and use `USE_LLM=1 bash share_traces.sh`. Never commit keys or use real customer data.

## Review guide

1. Start with cases.json. Each row has visit, input key, free text and question. A null key means no answer. The ten JSONL examples are labelled samples only.
2. Follow agent.py from calling through conditional detail extraction, decision, optional handoff and save. Opt-out suppresses later calls within the same store. Urgent cases enter the review queue. A human resolution UI is outside the simulation.
3. Compare visit 3 with visit 9. Absence contradicts confirmation, so hold the slot. Explicit cancellation releases it. After the batch, fill compares initial slots to occupied slots and takes the first waiting customer for each vacancy. Previously unused capacity is excluded.
4. Explain the failure trace. A deliberate direct update attempts to double-book A at 09:00. The database rejects it and the transaction rolls back. The successful trace includes legitimate human referrals.
5. Discuss limits. One call per visit and one visit per customer per run. The batch holds a global advisory lock during each call, including model work. A production service should extract first and lock briefly when committing. The Mongo write follows the SQL commit. A crash could leave incomplete evidence. The proposed integration uses an outbox, retries and reconciliation. Offline language rules can miss paraphrases or negation. Production needs evaluation on representative calls.

## Verification scope

The recorded run used PostgreSQL 16.2 and MongoDB 4.0.28 in isolated local processes. Compose targets PostgreSQL 16 and MongoDB 7 for local setup. Docker, hosted model calls and public sharing were not exercised in the recorded run. The three-minute video uses captions and synthetic narration over recorded results. Review the code and verify the links before submitting.