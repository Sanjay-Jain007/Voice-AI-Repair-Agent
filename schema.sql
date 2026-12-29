CREATE TABLE customers (
  id INT PRIMARY KEY, name TEXT NOT NULL, do_not_call BOOLEAN DEFAULT FALSE
);
CREATE TABLE technicians (id TEXT PRIMARY KEY);
CREATE TABLE visits (
  id INT PRIMARY KEY, customer INT UNIQUE REFERENCES customers(id),
  status TEXT NOT NULL, reason TEXT NOT NULL DEFAULT ''
);
CREATE TABLE waiting_list (
  rank INT PRIMARY KEY, customer INT UNIQUE REFERENCES customers(id),
  state TEXT DEFAULT 'waiting'
);
CREATE TABLE call_responses (
  id SERIAL PRIMARY KEY, visit INT REFERENCES visits(id), kind TEXT NOT NULL,
  response TEXT NOT NULL, recorded_at TIMESTAMPTZ DEFAULT now()
);
CREATE TABLE schedule (
  day DATE NOT NULL, technician TEXT REFERENCES technicians(id),
  slot TEXT CHECK (slot IN ('09:00','11:00','14:00','16:00')),
  visit INT UNIQUE NOT NULL REFERENCES visits(id),
  PRIMARY KEY(day, technician, slot)
);
