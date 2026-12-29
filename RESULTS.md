# Observed results

Offline simulation for 2026-12-30 IST. Cases 1–8 are required. Cases 9 and 10 are controls.

| Visit | Input | Status | Reason |
|---|---|---|---|
| 1 | 7 | review | Invalid selection |
| 2 | No answer | review | No answer |
| 3 | 1 · Actually, I will not be home | review | Customer unavailable after confirmation |
| 4 | 3 · Come sometime after lunch, maybe | review | Unclear or missing visit details |
| 5 | 3 · Washer leaking, near Library, 9 am | review | Requested slot full |
| 6 | 1 · Burning smell from oven, near School, 11 am | review | Urgent appliance issue |
| 7 | 1 · Fridge is warm, near Park, 2 pm · How much will the repair cost? | review | Question outside approved FAQ |
| 8 | Do not call me again | review | Do not call request |
| 9 | 2 | cancelled | Customer cancelled |
| 10 | 1 · फ्रिज ठंडा नहीं हो रहा, मंदिर के पास, शाम 4 बजे · What is the inspection fee? | confirmed | Requested time matches reservation |

Visit 6 has priority. Visit 8 has future calls disabled. All eight review holds retain the original reservation. Visit 10 received the approved INR 299 inspection fee. Visit 11 replaced visit 9 on technician C at 14:00. Three customers remain waiting.

| Technician | Time | Visit | Customer | Status |
|---|---|---|---|---|
| A | 09:00 | 1 | Mock 1 | review |
| A | 11:00 | 4 | Mock 4 | review |
| A | 14:00 | 7 | Mock 7 | review |
| A | 16:00 | 10 | Mock 10 | confirmed |
| B | 09:00 | 2 | Mock 2 | review |
| B | 11:00 | 5 | Mock 5 | review |
| B | 14:00 | 8 | Mock 8 | review |
| C | 09:00 | 3 | Mock 3 | review |
| C | 11:00 | 6 | Mock 6 | review |
| C | 14:00 | 11 | Mock 11 | reserved |

See [database output](evidence/run.json), [test log](evidence/tests.txt), [constraint failure](evidence/collision.json), [successful trace](evidence/success_trace.json) and [failed trace](evidence/failure_trace.json).
