"""Build local and OpenAI-format preview archives from the checked manifests."""

import argparse
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = "skills/kaupakaupa-shopping"
TAXONOMY = SKILL + "/references/taxonomy"
COMMON = (
    SKILL + "/scripts/taxonomy.py",
    TAXONOMY + "/index.json",
    TAXONOMY + "/LICENSE",
    TAXONOMY + "/tree.tsv",
    "LICENSE",
    "plugin.json",
    "mcp.json",
    ".claude-plugin/icon.png",
    "skills/kaupakaupa-shopping/SKILL.md",
    "skills/kaupakaupa-shopping/references/recipes.md",
)
LOCAL = (".agents/plugins/marketplace.json", ".claude-plugin/plugin.json",
         ".claude-plugin/marketplace.json", ".mcp.json", "README.md")
SECRET = re.compile(
    rb"-----BEGIN [A-Z ]*PRIVATE KEY-----|\bgh[pousr]_[A-Za-z0-9]{36,}\b"
    rb"|\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b|\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"
)


def archive(format_name):
    files = {}
    locales = json.loads((ROOT / TAXONOMY / "index.json").read_text())["locales"]
    tables = tuple(f"{TAXONOMY}/{locale}.tsv" for locale in locales)
    for name in COMMON + tables + (LOCAL if format_name == "local" else ()):
        path = ROOT / name
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"Expected a regular, contained file: {name}")
        files[name] = path.read_bytes()
    if format_name == "openai-preview":
        config = json.loads(files["mcp.json"])
        config["mcpServers"]["kaupakaupa"]["extensions"] = {
            "com.openai": {"auth": {"type": "none"}}
        }
        files["mcp.json"] = (json.dumps(config, indent=2) + "\n").encode()
    else:
        repo = json.loads(files["plugin.json"])["repository"].encode()
        files["README.md"] = re.sub(
            rb"\]\((docs/[^)\s]+)\)",
            lambda match: b"](" + repo + b"/blob/main/" + match[1] + b")",
            files["README.md"],
        )

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as output:
        for name, data in sorted(files.items()):
            if not name.endswith(".png") and SECRET.search(data):
                raise ValueError(f"Possible credential in {name}")
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            # Compress the multilingual tables. Pin the build environment for release hashes.
            if name.endswith(".tsv"):
                entry.compress_type = zipfile.ZIP_DEFLATED
            output.writestr(entry, data)
    with zipfile.ZipFile(buffer) as output:
        if output.namelist() != sorted(files) or output.testzip() is not None:
            raise ValueError("Unexpected archive contents or invalid CRC")
        entries = output.infolist()
        if len(entries) > 5000 or sum(entry.file_size for entry in entries) > 512 * 1024 * 1024:
            raise ValueError("Archive exceeds the submission entry or extracted-size limit")
        if any(entry.file_size > 100 * 1024 * 1024 for entry in entries):
            raise ValueError("Archive member exceeds the submission size limit")
    if len(buffer.getvalue()) > 100_000_000:
        raise ValueError("Compressed archive exceeds the 100 MB submission limit")
    return buffer.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=("local", "openai-preview"), default="local")
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    name = f"{manifest['name']}-{manifest['version']}-{args.format}.zip"
    data = archive(args.format)
    if data != archive(args.format):
        raise ValueError("The two builds have different bytes")
    args.output.mkdir(parents=True, exist_ok=True)
    path = args.output / name
    path.write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    path.with_suffix(".zip.sha256").write_text(f"{digest}  {name}\n", encoding="utf-8")
    print(f"{digest}  {path}")


if __name__ == "__main__":
    main()
