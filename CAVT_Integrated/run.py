"""Serve the compiled interface and API from the same origin."""
import os
import getpass
import socket
from pathlib import Path
import webbrowser
import threading
import sys
import uvicorn

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
from archive import bootstrap
from cavt_api import create_app

def configure_cloud():
    if os.getenv("CAVT_CLOUD")!="1":
        print("Local search only. Use Start-Diwan-Cloud.cmd for generated answers.")
        return
    if not os.getenv("OPENAI_MODEL"):
        sys.exit("Set OPENAI_MODEL or use Start-Diwan-Cloud.cmd.")
    try:
        import openai
    except ImportError:
        sys.exit(f'Install the OpenAI package first using "{sys.executable}" -m pip install openai')
    if not os.getenv("OPENAI_API_KEY","").strip():
        if not sys.stdin.isatty():
            sys.exit("Use an interactive terminal or set OPENAI_API_KEY before launch.")
        key=getpass.getpass("OpenAI API key (hidden, this run only): ").strip()
        if not key:
            sys.exit("Cloud startup cancelled. No API key provided.")
        os.environ["OPENAI_API_KEY"]=key
    from assistant_service import client
    client()
    print("Cloud AI configured for",os.environ["OPENAI_MODEL"],flush=True)
    print("Questions, relevant chat context and document content may be sent to OpenAI.")


if __name__ == "__main__":
    if not (ROOT/"diwan-frontend/dist/index.html").exists():
        sys.exit("Build the frontend first. See README.md.")
    port = int(os.getenv("CAVT_PORT","8000"))
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1",port))
        except OSError:
            sys.exit(f"Port {port} is unavailable. Stop the previous server with Ctrl+C or set CAVT_PORT.")
    configure_cloud()
    if os.getenv("CAVT_EMBEDDINGS"):
        from assistant_service import encoder
        encoder()
    data = ROOT / ".cavt-data"
    data.mkdir(exist_ok=True)
    url = os.getenv("CAVT_INTEGRATED_URL") or "sqlite:///" + str(data/"diwan.db")
    print("Preparing Diwan. First start imports the archive...", flush=True)
    credentials = bootstrap(url)
    if credentials:
        path = data / "demo-passwords.txt"
        with path.open("a",encoding="utf8") as f:
            for user,password in credentials.items():
                print(f"{user}: {password}",file=f)
        print("Local demo passwords saved in",path)
    if "--no-browser" not in sys.argv:
        threading.Timer(2,webbrowser.open,args=(f"http://127.0.0.1:{port}/",)).start()
    uvicorn.run(create_app(url),host="127.0.0.1",port=port)
