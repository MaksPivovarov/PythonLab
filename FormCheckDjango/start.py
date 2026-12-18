import os
import socket
import webbrowser
from threading import Timer
from pathlib import Path
import sys

base = Path(__file__).resolve().parent
local = base / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
if __name__ == "__main__" and local.exists() and Path(sys.prefix) != base / ".venv":
    import subprocess
    raise SystemExit(subprocess.call([str(local), str(base / "start.py")], cwd=base))

import django
from django.core.management import call_command

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

if __name__ == "__main__":
    call_command("migrate", interactive=False, verbosity=0)
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", 8000))
        except OSError:
            sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    address = f"127.0.0.1:{port}"
    print(f"Открой http://{address}/ в браузере. Для остановки нажми Ctrl+C.")
    Timer(1.5, webbrowser.open, args=(f"http://{address}/",)).start()
    call_command("runserver", address, use_reloader=False)
