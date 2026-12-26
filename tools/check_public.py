"""Check the Git index without printing sensitive values."""
import re
import subprocess
import sys
from pathlib import Path

patterns = {
    "private key": rb"-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----",
    "firebase key": rb"AIza[\w-]{35}",
    "JWT": rb"eyJ[\w-]{10,}\.eyJ[\w-]{10,}\.[\w-]{12,}",
    "provider token": rb"(?:APP_USR-|sk_live_|ghp_|github_pat_|xox[baprs]-)[\w-]{16,}",
    "session": rb'(?i)"(?:refreshToken|idToken|private_key)"\s*:\s*"[^"]{20,}"',
    "production identifier": rb"(?i)smart-point-pdv-[a-z0-9]+|smartpointpdv\.(?:app|com\.br)",
    "local path": rb"/Users[/][^/\s]+/|/var[/]www/",
}
files = subprocess.check_output(["git", "ls-files", "-z"]).split(b"\0")
errors = []
for raw in filter(None, files):
    path = raw.decode()
    if Path(path).name in {".env", "config.js"} or (
        path.startswith(".env.") and path != ".env.example"
    ) or Path(path).suffix.lower() in {".json", ".pyc", ".pem", ".key", ".p12", ".pfx", ".log"}:
        errors.append(f"{path}: arquivo proibido")
        continue
    data = subprocess.check_output(["git", "show", ":" + path])
    if b"\0" in data and path not in {
        "client_desktop/Etiqueta.png", "client_desktop/SmartPoint-Icon.png"
    }:
        errors.append(f"{path}: binário não revisado")
    for name, regex in patterns.items():
        if re.search(regex, data):
            errors.append(f"{path}: {name}")
if errors:
    sys.exit("\n".join(errors))
print(f"Verificados {len(files)-1} arquivos no índice.")
