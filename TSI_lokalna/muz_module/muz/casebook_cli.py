"""Local casebook commands; explicitly selected files only."""
import argparse
import json
from datetime import date
from pathlib import Path

from .adapter.csv_import import LSFRecord
from .casebook import Casebook


def main():
    parser = argparse.ArgumentParser(description="MUZ: sprawy i rozliczanie planu")
    parser.add_argument("--db", required=True, help="Lokalny plik bazy SQLite")
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("add")
    for field in ("title", "kind", "deadline", "next-step"):
        add.add_argument("--" + field, required=True)
    listing = sub.add_parser("list")
    listing.add_argument("--today", required=True)
    update = sub.add_parser("update")
    for field in ("id", "status", "next-step"):
        update.add_argument("--" + field, required=True)
    update.add_argument("--outcome", default="")
    plan = sub.add_parser("plan", help="JSON: start, end, limits_gr")
    plan.add_argument("--input", required=True)
    rec = sub.add_parser("reconcile", help="JSON: records, categories, as_of, coverage_confirmed")
    rec.add_argument("--id", required=True)
    rec.add_argument("--input", required=True)
    args = parser.parse_args()
    book = Casebook(args.db)
    try:
        if args.command == "add":
            result = {"id": book.create(args.title, args.kind, args.deadline, args.next_step)}
        elif args.command == "list":
            result = book.list(today=args.today)
        elif args.command == "update":
            book.update(args.id, status=args.status, next_step=args.next_step, outcome=args.outcome)
            result = {"id": args.id, "status": args.status}
        else:
            data = json.loads(Path(args.input).read_text(encoding="utf-8-sig"))
            if args.command == "plan":
                result = {"id": book.save_plan(**data)}
            else:
                records = [LSFRecord(**(r | {"date": date.fromisoformat(r["date"])})) for r in data.pop("records")]
                result = book.reconcile_plan(args.id, records, **data)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    finally:
        book.close()


if __name__ == "__main__":
    main()
