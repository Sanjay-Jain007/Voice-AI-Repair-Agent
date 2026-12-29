import unittest
import json
import os
from unittest.mock import patch
from psycopg.errors import UniqueViolation
from demo import CASES, ROOT
from storage import Store
from agent import build, invoke, fill
from language import answer, extractor, Details


@patch.dict(os.environ, {"USE_LLM": "0"})
class TestLanguage(unittest.TestCase):
    def test_labels(self):
        samples = (ROOT / "examples.jsonl").read_text(encoding="utf8").splitlines()
        self.assertEqual(len(samples), 10)
        chain = extractor()
        for line in samples:
            case = json.loads(line)
            with self.subTest(case=case["input"]):
                self.assertEqual(chain.invoke({"text": case["input"]}), Details(**case["output"]))

    def test_retrieval(self):
        self.assertEqual(answer("What is the inspection fee?")[0], "fee")
        self.assertEqual(answer("जांच शुल्क कितना है?")[0], "fee")
        self.assertIsNone(answer("How much will the repair cost?")[0])
        self.assertIsNone(answer("What is the inspection fee and total cost?")[0])


class TestFlow(unittest.TestCase):
    def setUp(self):
        self.store = Store()
        self.addCleanup(self.store.close)
        with patch.dict(os.environ, {"USE_LLM": "0"}):
            self.graph = build(self.store)
        self.before = self.store.schedule()

    def call(self, *row):
        with patch.dict(os.environ, {"USE_LLM": "0"}):
            return invoke(self.store, self.graph, row)

    def test_all_eight_and_controls(self):
        reasons = [
            "Invalid selection",
            "No answer",
            "Customer unavailable after confirmation",
            "Unclear or missing visit details",
            "Requested slot full",
            "Urgent appliance issue",
            "Question outside approved FAQ",
            "Do not call request",
        ]
        calls = [self.call(*row) for row in CASES]
        self.assertEqual([c["reason"] for c in calls[:8]], reasons)
        self.assertTrue(calls[5]["urgent"])
        self.assertIsNone(calls[6]["source"])
        self.assertEqual(calls[8]["status"], "cancelled")
        self.assertEqual(calls[9]["status"], "confirmed")
        self.assertEqual(calls[9]["details"]["landmark"], "मंदिर")
        self.assertEqual(calls[9]["source"], "fee")
        self.assertEqual(self.store.calls.count_documents({"human": True}), 8)
        self.assertEqual(
            self.store.run("SELECT count(*) FROM call_responses WHERE kind='key'").fetchone()[0], 10
        )
        self.assertEqual(
            self.store.run("SELECT response FROM call_responses WHERE visit=2").fetchone()[0],
            "[no answer]",
        )
        self.assertTrue(self.call(8, "1", "", "")["blocked"])
        fill(self.store, self.before)
        fill(self.store, self.before)
        after = self.store.schedule()
        self.assertEqual(len(after), 10)
        self.assertIn(("C", "14:00", 11, "Mock 11", "reserved"), after)
        for t, h, v, *_ in self.before:
            if v <= 8:
                self.assertTrue(any(r[:3] == (t, h, v) for r in after))

    def test_move_and_fill(self):
        r = self.call(1, "3", "Fridge leaking, near Park, 4 pm", "")
        self.assertEqual(r["status"], "moved")
        fill(self.store, self.before)
        self.assertIn(("A", "09:00", 11, "Mock 11", "reserved"), self.store.schedule())
        self.assertEqual(len(self.store.schedule()), 11)

    def test_slot_protected(self):
        with self.assertRaises(UniqueViolation):
            self.store.run("UPDATE schedule SET technician='A',slot='09:00' WHERE visit=10")
        self.assertEqual(self.before, self.store.schedule())

    def test_opt_out_in_reply(self):
        self.assertTrue(self.call(10, "1", "मुझे दोबारा फोन मत करें", "")["stop"])
        self.assertTrue(self.call(10, "2", "", "")["blocked"])

    def test_urgent_in_hindi(self):
        self.assertTrue(self.call(6, "1", "गीजर से जलने की गंध आ रही है", "")["urgent"])

    def test_missing_landmark(self):
        self.assertTrue(self.call(10, "1", "Oven leaking, 4 pm", "")["human"])


if __name__ == "__main__":
    unittest.main()
