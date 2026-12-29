"""Each simulation gets its own schema and Mongo database. No prior runs are dropped."""

from pathlib import Path
import os
import uuid

import psycopg
from psycopg import sql
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parent


class Store:
    def __init__(self):
        self.name = "demo_" + uuid.uuid4().hex[:12]
        self.pg = psycopg.connect(
            os.getenv("PG_DSN", "postgresql://postgres:demo@localhost:55432/repairs"),
            autocommit=True,
            connect_timeout=5,
        )
        self.mongo = MongoClient(
            os.getenv("MONGO_URI", "mongodb://localhost:57017"), serverSelectionTimeoutMS=4000
        )
        self.calls = self.mongo[self.name].calls
        self.calls.create_index("visit", unique=True)
        self.run("SET TIME ZONE 'Asia/Kolkata'")
        ident = sql.Identifier(self.name)
        with self.pg.transaction():
            self.run(sql.SQL("CREATE SCHEMA {}").format(ident))
            self.run(sql.SQL("SET search_path TO {}").format(ident))
            self.run((ROOT / "schema.sql").read_text())
            self.run("INSERT INTO customers SELECT i,'Mock '||i FROM generate_series(1,14) AS i")
            self.run("INSERT INTO technicians VALUES ('A'),('B'),('C')")
            self.run(
                "INSERT INTO visits(id,customer,status) SELECT id,id,'pending' FROM customers WHERE id<=10"
            )
            self.run(
                "INSERT INTO waiting_list(rank,customer) SELECT id-10,id FROM customers WHERE id>10"
            )
            self.run("""INSERT INTO schedule SELECT CURRENT_DATE+1,
                       (ARRAY['A','B','C'])[(id-1)%3+1],
                       (ARRAY['09:00','11:00','14:00','16:00'])[(id-1)/3+1],id FROM visits""")

    def run(self, query, *params):
        return self.pg.execute(query, params or None)

    def schedule(self):
        return self.run((ROOT / "schedule.sql").read_text()).fetchall()

    def close(self):
        self.mongo.close()
        self.pg.close()
