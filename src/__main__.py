import argparse
import json
from pathlib import Path
from .engine import audit
from .samples import samples
from .store import Store


def main():
    parser = argparse.ArgumentParser(description="CallGuard voice agent safety auditor")
    parser.add_argument("command", choices=["demo", "serve", "audit", "batch", "benchmark"])
    parser.add_argument("--input", type=Path)
    parser.add_argument("--db", default="runtime/callguard.sqlite3")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--count", type=int, default=100000)
    args = parser.parse_args()
    if args.command == "audit":
        if not args.input:
            parser.error("audit requires --input")
        print(json.dumps(audit(json.loads(args.input.read_text(encoding="utf-8"))), indent=2))
        return
    if args.command == "benchmark":
        from .benchmark import run
        print(json.dumps(run(args.count), indent=2))
        return
    Path(args.db).parent.mkdir(parents=True, exist_ok=True)
    store = Store(args.db)
    if args.command == "batch":
        if not args.input:
            parser.error("batch requires --input JSONL")
        with args.input.open(encoding="utf-8-sig") as stream:
            for line_number, line in enumerate(stream, 1):
                if line.strip():
                    try:
                        result, created = store.ingest(json.loads(line))
                        print(json.dumps({"line": line_number, "created": created, "result": result}))
                    except ValueError as exc:
                        parser.exit(1, f"line {line_number}: {exc}\n")
        return
    for call in samples():
        store.ingest(call)
    if args.command == "demo":
        print(json.dumps({"summary": store.summary(), "integrity": store.verify(), "calls": store.list()}, indent=2))
    else:
        from .server import serve
        serve(store, args.host, args.port)


if __name__ == "__main__":
    main()
