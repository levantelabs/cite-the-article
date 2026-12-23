"""cite [serve [--port N] [--no-open] | ask "question" | search "words" | mcp | build]"""
import sys


def main(argv: list[str] | None = None):
    argv = sys.argv[1:] if argv is None else argv
    command, rest = (argv or ["serve"])[0], argv[1:]
    if command == "serve":
        import socket
        import threading
        import webbrowser

        import uvicorn
        port = int(rest[rest.index("--port") + 1]) if "--port" in rest[:-1] else 8650
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                sys.exit(f"Port {port} is in use. Try: cite serve --port {port + 1}")
        print(f"Cite the Article: http://127.0.0.1:{port} (Ctrl+C to stop)")
        if "--no-open" not in rest:
            threading.Timer(1.5, webbrowser.open, [f"http://127.0.0.1:{port}"]).start()
        uvicorn.run("cite.web:app", host="127.0.0.1", port=port, log_level="warning")
    elif command == "ask" and rest:
        from .answer import FOUND, ask
        result = ask(" ".join(rest))
        print(f"\n{result['answer']}\n" if result["verdict"] != "unproven" else "\nNo quote held up, so there is no answer.\n")
        for p in result["points"]:
            print(f"- {p['text']}\n  {p['label']}: “{p['quote']}”" if p["status"] in FOUND
                  else f"- NOT PROVED, ignore: “{p['quote']}”")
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
    main()
