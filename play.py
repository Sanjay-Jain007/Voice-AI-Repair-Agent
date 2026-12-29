"""Try a single text interaction against a fresh set of mock reservations."""

from agent import build, invoke, fill, MENU, ASK
from storage import Store
import json

if __name__ == "__main__":
    store = Store()
    try:
        before = store.schedule()
        print("Mock visit 1 | technician A at 09:00. Leave blank to simulate no answer.")
        key = input(MENU + " ").strip() or None
        reply, question = "", ""
        if key in ("1", "3"):
            reply = input(ASK + " ")
            question = input("Any question? (optional) ")
        r = invoke(store, build(store), [1, key, reply, question])
        fill(store, before)
        print(json.dumps(r, ensure_ascii=False, indent=2))
        print(*store.schedule(), sep="\n")
    finally:
        store.close()
