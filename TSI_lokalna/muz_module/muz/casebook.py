"""Persistent cases and explicit plan-versus-actual reconciliation (local SQLite)."""
from __future__ import annotations

import json
import sqlite3
from datetime import date
from uuid import uuid4

STATUSES = {"open", "in_progress", "waiting", "done", "cancelled"}


class Casebook:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS cases (
                id TEXT PRIMARY KEY, title TEXT NOT NULL, kind TEXT NOT NULL,
                deadline TEXT NOT NULL, next_step TEXT NOT NULL, status TEXT NOT NULL,
                outcome TEXT NOT NULL DEFAULT '');
            CREATE TABLE IF NOT EXISTS events (
                seq INTEGER PRIMARY KEY, case_id TEXT NOT NULL, payload TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS plans (id TEXT PRIMARY KEY, payload TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS reconciliations (
                seq INTEGER PRIMARY KEY, plan_id TEXT NOT NULL, payload TEXT NOT NULL);
        """)

    def close(self):
        self.db.close()

    def create(self, title, kind, deadline, next_step):
        if not all(isinstance(v, str) and v.strip() for v in (title, kind, next_step)):
            raise ValueError("Sprawa wymaga tytulu, rodzaju i nastepnego kroku")
        deadline = date.fromisoformat(str(deadline)).isoformat()
        identifier = uuid4().hex
        with self.db:
            self.db.execute("INSERT INTO cases(id,title,kind,deadline,next_step,status) VALUES(?,?,?,?,?,?)",
                            (identifier, title, kind, deadline, next_step, "open"))
            self._event(identifier, {"operation": "created", "deadline": deadline})
        return identifier

    def _event(self, identifier, payload):
        self.db.execute("INSERT INTO events(case_id,payload) VALUES(?,?)",
                        (identifier, json.dumps(payload, ensure_ascii=False)))

    def update(self, identifier, *, status, next_step, outcome=""):
        if status not in STATUSES:
            raise ValueError("Nieznany status")
        if not isinstance(next_step, str) or not next_step.strip():
            raise ValueError("Podaj nastepny krok albo opis zakonczenia")
        if status == "done" and not outcome.strip():
            raise ValueError("Zamkniecie sprawy wymaga zapisu wyniku")
        with self.db:
            before = self.db.execute("SELECT * FROM cases WHERE id=?", (identifier,)).fetchone()
            if before is None:
                raise KeyError(identifier)
            self.db.execute("UPDATE cases SET status=?,next_step=?,outcome=? WHERE id=?",
                            (status, next_step, outcome, identifier))
            self._event(identifier, {"operation": "updated", "before": dict(before),
                                     "status": status, "next_step": next_step, "outcome": outcome})

    def list(self, *, today):
        today = date.fromisoformat(str(today)).isoformat()
        return [dict(r) | {"overdue": r["deadline"] < today and r["status"] not in {"done", "cancelled"}}
                for r in self.db.execute("SELECT * FROM cases ORDER BY deadline,id")]

    def history(self, identifier):
        return [json.loads(r[0]) for r in self.db.execute(
            "SELECT payload FROM events WHERE case_id=? ORDER BY seq", (identifier,))]

    def save_plan(self, *, start, end, limits_gr):
        # Validate the same contract before persisting an immutable plan.
        reconcile([], start=start, end=end, as_of=start, limits_gr=limits_gr, categories={})
        identifier = uuid4().hex
        payload = dict(start=str(start), end=str(end), limits_gr=limits_gr)
        with self.db:
            self.db.execute("INSERT INTO plans VALUES(?,?)", (identifier, json.dumps(payload)))
        return identifier

    def reconcile_plan(self, identifier, records, *, as_of, categories, coverage_confirmed=False):
        row = self.db.execute("SELECT payload FROM plans WHERE id=?", (identifier,)).fetchone()
        if row is None:
            raise KeyError(identifier)
        result = reconcile(records, **json.loads(row[0]), as_of=as_of, categories=categories,
                           coverage_confirmed=coverage_confirmed)
        with self.db:
            self.db.execute("INSERT INTO reconciliations(plan_id,payload) VALUES(?,?)",
                            (identifier, json.dumps(result, ensure_ascii=False)))
        return result

    def reconciliations(self, identifier):
        return [json.loads(r[0]) for r in self.db.execute(
            "SELECT payload FROM reconciliations WHERE plan_id=? ORDER BY seq", (identifier,))]


def reconcile(records, *, start, end, as_of, limits_gr, categories, coverage_confirmed=False):
    """Explicit categories keyed by raw_hash; unknown spending remains unclassified.

    Inclusive period. Negative movements count as gross outflows; credits are
    reported separately, never silently treated as refunds or savings.
    """
    start, end, as_of = (date.fromisoformat(str(d)) for d in (start, end, as_of))
    if end < start or as_of < start:
        raise ValueError("Niepoprawny okres")
    if not limits_gr or any(not isinstance(k, str) or not k.strip() or type(v) is not int or v < 0
                            for k, v in limits_gr.items()):
        raise ValueError("Limity musza byc nieujemnymi kwotami w groszach")
    spent = {k: 0 for k in limits_gr}
    unknown, credits, seen, count = 0, 0, {}, 0
    for r in records:
        if not start <= r.date <= min(end, as_of):
            continue
        if r.currency != "PLN":
            raise ValueError("Brak przeliczenia waluty na PLN")
        if type(r.amount_gr) is not int or not r.raw_hash:
            raise ValueError("Wymagane grosze calkowite i identyfikator transakcji")
        signature = (r.date, r.amount_gr, r.currency, r.counterparty, r.description)
        if r.raw_hash in seen:
            if seen[r.raw_hash] != signature:
                raise ValueError("Sprzeczne transakcje o tym samym identyfikatorze")
            continue
        seen[r.raw_hash] = signature
        count += 1
        if r.amount_gr >= 0:
            credits += r.amount_gr
            continue
        category = categories.get(r.raw_hash)
        if category not in spent:
            unknown -= r.amount_gr
        else:
            spent[category] -= r.amount_gr
    complete = bool(coverage_confirmed and as_of >= end and unknown == 0)
    rows = [{"category": k, "planned_gr": limit, "actual_gr": spent[k],
             "remaining_gr": limit - spent[k], "overrun_gr": max(0, spent[k] - limit)}
            for k, limit in limits_gr.items()]
    return {"schema": "muz.reconciliation/1", "start": start.isoformat(), "end": end.isoformat(),
            "as_of": as_of.isoformat(), "status": "complete" if complete else "provisional",
            "coverage_confirmed": bool(coverage_confirmed), "rows": rows,
            "unclassified_outflow_gr": unknown, "credits_gr": credits,
            "total_outflow_gr": sum(spent.values()) + unknown, "transactions": count,
            "note": "Pozostalosc limitu nie jest potwierdzona oszczednoscia. Wplywy sa wykazane osobno."}
