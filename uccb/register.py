"""Add or remove only the UCCB server in an existing Antigravity config."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile

from uccb.validation import read_json

KIT = Path(__file__).resolve().parents[1]


def entry():
    executable = KIT / ".uccb-venv/Scripts/python.exe"
    if not executable.is_file():
        raise ValueError("Install the UCCB environment first")
    return dict(command=str(executable),
                args=["-B", str(KIT / "uccb_stdio.py"), "--root", str(KIT / ".uccb-data")])


def edit(path, remove=False):
    original = path.read_bytes()
    config = read_json(original.decode("utf-8-sig"))
    servers = config.get("mcpServers")
    if not isinstance(servers, dict):
        raise ValueError("Missing Antigravity mcpServers object")
    expected = entry()
    if remove:
        if servers.get("uccb") != expected:
            raise ValueError("UCCB entry does not match this installation")
        del servers["uccb"]
    elif "uccb" in servers:
        if servers["uccb"] == expected:
            return dict(changed=False, servers=sorted(servers))
        raise ValueError("Another UCCB entry already exists")
    else:
        servers["uccb"] = expected
    updated = (json.dumps(config, ensure_ascii=False, indent=2) + "\n").encode()
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".uccb-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(updated)
            stream.flush()
            os.fsync(stream.fileno())
        if path.read_bytes() != original:
            raise ValueError("Antigravity configuration changed during update")
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)
    verified = path.read_bytes()
    if verified != updated:
        raise RuntimeError("Config verification failed after write")
    return dict(changed=True, servers=sorted(servers),
                prior_sha256=hashlib.sha256(original).hexdigest(),
                updated_sha256=hashlib.sha256(verified).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("--remove", action="store_true")
    args = parser.parse_args()
    print(json.dumps(edit(args.config.resolve(strict=True), args.remove), indent=2))
