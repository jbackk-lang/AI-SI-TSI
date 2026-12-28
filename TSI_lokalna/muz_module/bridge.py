"""Structured TSI task -> existing MUZ engine. No learned finance router yet."""
from __future__ import annotations

from dataclasses import asdict
from datetime import date, timedelta

from muz import decisions, pipeline


def budget_task(ctx: dict, *, today: date, profile: dict, command: str) -> dict:
    records = ctx["records"]
    if not records:
        raise ValueError("Brak transakcji do analizy")
    if any(r.currency != "PLN" for r in records):
        raise ValueError("Plan wymaga jednej waluty PLN; brak przeliczenia kursowego")
    if any(r.date > today for r in records):
        raise ValueError("Historia zawiera przyszle transakcje")
    plan = decisions.cycle_plan(records, ctx["streams"], today=today, profile=profile,
                                categories=ctx.get("categories"))
    allocated = (plan.reserve_gr + plan.allowance_gr + plan.to_fund_gr
                 + plan.to_buffer_gr + plan.to_debt_gr + plan.left_gr)
    if plan.balance_gr is not None and plan.balance_gr >= plan.reserve_gr:
        if allocated != plan.balance_gr:
            raise RuntimeError("Niespojny bilans przydzialu")
    missing = []
    if plan.balance_gr is None:
        missing.append("aktualne saldo")
    elif plan.balance_date and (today - plan.balance_date).days > 3:
        missing.append("potwierdzenie aktualnego salda")
    if plan.need_day_gr <= 0:
        missing.append("historia codziennych wydatkow na zycie")
    dec, dec_sha = pipeline.load_frozen(pipeline.DECISION)
    drafts, reasons = [], []
    for stream in ctx["monthly"]:
        result = pipeline.run_stream(stream, ctx["frames"][stream.stream_id], ctx=ctx,
                                     dec=dec, dec_sha=dec_sha, profile=profile, today=today)
        if result["plan"] is not None and result["plan"]["executor"] == "letter":
            drafts.append(result["plan"])
        elif result.get("reason"):
            reasons.append({"stream": stream.counterparty, "reason": result["reason"]})
    return {
        "schema": "tsi.muz.budget_task/1", "command": command,
        "dispatch": "structured_task", "as_of": today.isoformat(),
        "synthetic": bool(profile.get("synthetic", False)),
        "status": "needs_data" if missing else "draft_ready",
        "missing_data": missing, "plan": asdict(plan),
        "reserve_horizon": (plan.next_payday + timedelta(days=3)).isoformat(),
        "reserve_note": "Polityka MUZ obejmuje dodatkowe 3 dni po przewidywanej wyplacie",
        "policy_note": "Progi 80%/75% to zalozenia symulacji MUZ, wymagaja oceny uzytkownika",
        "drafts": drafts, "reasons": reasons,
        "evidence": {"inputs": ctx.get("inputs", {}), "thresholds_sha256": ctx["th_sha"],
                     "decision_sha256": dec_sha, "vendor_sha256": ctx["vendor_sha"]},
        "external_actions": [],
    }


def render_report(result: dict) -> str:
    p = result["plan"]
    zl = decisions.zl
    lines = ["TSI-MUZ — analiza budżetu", "",
             "DANE SYNTETYCZNE — demonstracja" if result["synthetic"] else "Projekt do sprawdzenia",
             f"Stan na: {result['as_of']}", f"Polecenie: {result['command']}", "",
             "Status: " + ("wymaga danych" if result["missing_data"] else "projekt gotowy do sprawdzenia"),
             f"Saldo: {zl(p['balance_gr'])}",
             f"Przewidywana wypłata: {p['next_payday']}",
             f"Rezerwa na opłaty do {result['reserve_horizon']}: {zl(p['reserve_gr'])}"]
    lines += [f"  {d}: {name} — {zl(amount)}" for d, name, amount in p["due"]]
    living = zl(p['allowance_gr']) if p['need_day_gr'] > 0 else "nieustalone — brak historii zakupów"
    lines += [f"Na życie w tym cyklu: {living}",
              f"Do funduszu nieregularnego: {zl(p['to_fund_gr'])}",
              f"Do bufora: {zl(p['to_buffer_gr'])}",
              f"Na nadpłatę długu: {zl(p['to_debt_gr'])}",
              f"Wstępna pozostałość przed uzupełnieniem danych: {zl(p['left_gr'])}",
              f"Niedobór według dostępnych danych: {zl(p['shortfall_gr'])}", "",
              result["reserve_note"], result["policy_note"]]
    if result["missing_data"]:
        lines += ["", "Do uzupełnienia: " + ", ".join(result["missing_data"])]
    lines += ["", f"Przygotowane projekty pism: {len(result['drafts'])}.",
              "Projekty wymagają sprawdzenia i zatwierdzenia. Nie wysłano pism ani pieniędzy.",
              "Wywołanie jest zadaniem strukturalnym; router języka finansowego nie jest jeszcze wyuczony."]
    return "\n".join(lines) + "\n"
