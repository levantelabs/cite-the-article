"""python -m cite [serve | ask "question" | search "words" | mcp | build]"""
import sys


def main(argv: list[str]):
    command, rest = (argv or ["serve"])[0], argv[1:]
    if command == "serve":
        import threading
        import webbrowser

        import uvicorn
        if "--no-open" not in rest:
            threading.Timer(1.5, webbrowser.open, ["http://127.0.0.1:8650"]).start()
        uvicorn.run("cite.web:app", host="127.0.0.1", port=8650, log_level="warning")
    elif command == "ask" and rest:
        from .answer import ask
        result = ask(" ".join(rest))
        print(f"\n{result['answer']}\n" if result["verdict"] != "unproven" else "\nNo quote held up, so there is no answer.\n")
        for p in result["points"]:
            print(f"- {p['text']}\n  {p['label']}: “{p['quote']}”" if p["status"] != "missing"
                  else f"- NOT IN THE LAW, ignore: “{p['quote']}”")
        if result["missing"]:
            print(f"\nLeft open: {result['missing']}")
    elif command == "search" and rest:
        from .law import label
        from .search import search
        for p in search(" ".join(rest), 8):
            print(f"{label(p['id'].split('#')[0])}\n  {p['text'][:200]}\n")
    elif command == "mcp":
        from .mcp_server import server
        server.run()
    elif command == "build":
        from .build import build
        data = build()
        print(len(data["articles"]), "articles,", len(data["passages"]), "passages")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
