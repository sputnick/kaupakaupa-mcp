"""Verify the shipped ZIP and exercise its taxonomy outside the source checkout."""

import argparse
import hashlib
import json
import platform
import stat
import subprocess
import sys
import tempfile
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from test_mcp import McpConnection, check_search

ROOT = Path(__file__).resolve().parents[1]
SKILL = Path("skills/kaupakaupa-shopping")
HIDDEN_ROOTS = {"bu", "gc", "ma", "na", "pa", "se"}


def extract_package(archive, target):
    with zipfile.ZipFile(archive) as bundle:
        entries = bundle.infolist()
        names = [entry.filename for entry in entries]
        if len(names) != len(set(names)):
            raise ValueError("Duplicate archive paths")
        if len(entries) > 5000 or sum(entry.file_size for entry in entries) > 512 * 1024 * 1024:
            raise ValueError("Archive exceeds extraction limits")
        for entry in entries:
            path = Path(entry.filename)
            if (path.as_posix() != entry.filename or path.is_absolute() or ".." in path.parts or "\\" in entry.filename or
                    not (target / path).resolve().is_relative_to(target.resolve()) or
                    not stat.S_ISREG(entry.external_attr >> 16) or entry.file_size > 100 * 1024 * 1024):
                raise ValueError(f"Unsafe archive member: {entry.filename}")
        if bundle.testzip() is not None:
            raise ValueError("Archive CRC failed")
        bundle.extractall(target)
    return names


def verify(archive):
    started = time.monotonic()
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    checksum = archive.with_suffix(".zip.sha256").read_text().split()
    if checksum != [digest, archive.name]:
        raise ValueError("Checksum or archive filename mismatch")
    with tempfile.TemporaryDirectory(prefix="kaupakaupa-package-") as directory:
        work = Path(directory)
        package, outside = work / "extracted", work / "unrelated"
        outside.mkdir()
        names = extract_package(archive, package)
        required = {"LICENSE", "plugin.json", "mcp.json"}
        assert required <= set(names), f"Missing package files: {sorted(required - set(names))}"
        manifest = json.loads((package / "plugin.json").read_text())
        mcp = json.loads((package / "mcp.json").read_text())["mcpServers"]
        assert set(mcp) == {"kaupakaupa"}
        server = mcp["kaupakaupa"]
        assert server["type"] == "streamable-http"
        assert server["url"] == "https://mcp.kaupakaupa.is/mcp"
        local = (package / ".mcp.json").exists()
        if local:
            assert (package / "README.md").is_file()
            assert "extensions" not in server
            compatibility = json.loads((package / ".mcp.json").read_text())["mcpServers"]["kaupakaupa"]
            assert compatibility == {"type": "http", "url": server["url"]}
            for path in [".claude-plugin/plugin.json", ".claude-plugin/marketplace.json", ".agents/plugins/marketplace.json"]:
                assert (package / path).is_file()
            assert json.loads((package / ".claude-plugin/plugin.json").read_text())["version"] == manifest["version"]
        else:
            assert server["extensions"] == {"com.openai": {"auth": {"type": "none"}}}
        taxonomy = package / SKILL / "references/taxonomy"
        index = json.loads((taxonomy / "index.json").read_text())
        for name, expected in index["sha256"].items():
            assert hashlib.sha256((taxonomy / name).read_bytes()).hexdigest() == expected, name
        # Check allowed runtime areas independently of the packaging implementation.
        root_files = {"LICENSE", "plugin.json", "mcp.json", "README.md", ".mcp.json"}
        integration_files = {".claude-plugin/icon.png", ".claude-plugin/plugin.json",
                             ".claude-plugin/marketplace.json", ".agents/plugins/marketplace.json"}
        skill_files = {str(SKILL / path) for path in ["SKILL.md", "references/recipes.md", "scripts/taxonomy.py"]}
        taxonomy_files = {str(SKILL / "references/taxonomy" / path) for path in ["index.json", *index["sha256"]]}
        assert set(names) <= root_files | integration_files | skill_files | taxonomy_files
        assert skill_files | taxonomy_files <= set(names)
        assert not (package / "docs").exists(), "Private reports must never be shipped"
        interface = manifest["extensions"]["com.openai"]["interface"]
        for field in ("logo", "composerIcon"):
            assert (package / interface[field]).is_file()

        def lookup(*args):
            result = subprocess.run([sys.executable, str(package / SKILL / "scripts/taxonomy.py"), *args],
                                    cwd=outside, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15)
            if result.returncode:
                raise AssertionError(result.stderr)
            return json.loads(result.stdout)

        shoes = lookup("--locale", "is-IS", "--query", "Íþróttaskór", "--limit", "1")["results"][0]
        assert shoes["category_code"] == "aa-8-1"
        details = lookup("--locale", "is", "--code", shoes["category_code"])
        size = next(row for row in details["attributes"] if row["label"] == "Skóstærð")["attribute_id"]
        values = lookup("--locale", "is", "--code", shoes["category_code"], "--attribute", size,
                        "--value", "43", "--limit", "1")["values"]
        exact = values["results"][0]
        assert exact == {"value_id": "3040", "label": "43"}
        half = lookup("--locale", "is", "--code", shoes["category_code"], "--attribute", size,
                      "--value", "43.5", "--limit", "1")["values"]["results"][0]
        assert half == {"value_id": "3041", "label": "43.5"}
        # Resolve the same relation directly from TSVs: hosts need no Python helper.
        tree = {row[0]: row[1:] for row in (line.split("\t") for line in (taxonomy / "tree.tsv").read_text().splitlines())}
        assert size in tree[shoes["category_code"]][1:]
        raw = [line.split("\t") for line in (taxonomy / "is.tsv").read_text().splitlines()]
        assert ["V", size, exact["value_id"], exact["label"]] in raw
        assert ["C", shoes["category_code"], "Íþróttaskór"] in raw
        washer = lookup("--locale", "is", "--query", "þvottavelar", "--limit", "1")["results"][0]
        assert washer["category_code"] == "hg-9-8-6"
        english = lookup("--locale", "en-GB", "--query", "washing machines", "--limit", "1")["results"][0]
        assert english["category_code"] == washer["category_code"]
        attrs = lookup("--locale", "is", "--code", washer["category_code"])["attributes"]
        colour = next(row for row in attrs if row["label"] == "Litur")["attribute_id"]
        white = lookup("--locale", "en", "--code", washer["category_code"], "--attribute", colour,
                       "--value", "White", "--limit", "1")["values"]["results"][0]
        assert white == {"value_id": "3", "label": "White"}
        extended = lookup("--locale", "is", "--code", "aa-2-27")["attributes"]
        assert len({row["label"] for row in extended if row["attribute_id"] == "1"}) > 1
        all_matches = lookup("--locale", "en", "--query", "service", "--limit", "100")
        assert all(row["category_code"].split("-")[0] not in HIDDEN_ROOTS for row in all_matches["results"])
        for code in HIDDEN_ROOTS:
            result = subprocess.run([sys.executable, str(package / SKILL / "scripts/taxonomy.py"),
                                     "--code", code], cwd=outside, capture_output=True, text=True, timeout=15)
            assert result.returncode != 0 and "unavailable category" in result.stderr
        filters = [
            {"category_codes": [shoes["category_code"]], "attributes": [{"attribute_id": size, "value_ids": [exact["value_id"]]}]},
            {"category_codes": [washer["category_code"]], "attributes": [{"attribute_id": colour, "value_ids": [white["value_id"]]}]},
        ]
    return {"timestamp": datetime.now(timezone.utc).isoformat(), "archive": archive.name, "sha256": digest,
            "format": "local" if local else "openai-preview", "python": platform.python_version(),
            "archive_bytes": archive.stat().st_size, "files": len(names), "derived_filters": filters,
            "elapsed_seconds": round(time.monotonic() - started, 2), "offline": "passed"}


def live_filters(report):
    connection = McpConnection("https://mcp.kaupakaupa.is/mcp")
    report["live"] = []
    try:
        initialized = connection.request("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
            "clientInfo": {"name": "kaupakaupa-package-test", "version": "1.0.0"}})
        connection.headers["Mcp-Protocol-Version"] = initialized["protocolVersion"]
        connection.request("notifications/initialized", notification=True)
        for filters in report["derived_filters"]:
            observations = {}
            for mode in ("baseline", "filtered"):
                arguments = {"market": "is", "locale": "is", "in_stock_only": True, "page_size": 3,
                             "category_codes": filters["category_codes"]}
                if mode == "filtered":
                    arguments["attributes"] = filters["attributes"]
                answer = connection.request("tools/call", {"name": "search_products", "arguments": arguments})
                data = check_search(answer)
                assert type(data.get("total")) is int
                observations[mode] = {"arguments": arguments, "total": data["total"], "sample_count": len(data["products"]),
                                      "rate_limit": data.get("rate_limit"), "result": "passed"}
                time.sleep(1)
            report["live"].append(observations)
    finally:
        connection.close()
    report["live_note"] = "Four reads; counts are observations, not fixed expectations or size-specific stock proof."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path, nargs="*")
    parser.add_argument("--live", action="store_true", help="also make four reads using the first archive's derived filters")
    parser.add_argument("--output", type=Path, default=ROOT / "dist/package-tests")
    args = parser.parse_args()
    version = json.loads((ROOT / "plugin.json").read_text())["version"]
    archives = args.archives or [ROOT / f"dist/kaupakaupa-{version}-{kind}.zip" for kind in ("local", "openai-preview")]
    args.output.mkdir(parents=True, exist_ok=True)
    for index, archive in enumerate(archives):
        report = verify(archive.resolve())
        if args.live and index == 0:
            live_filters(report)
        (args.output / (archive.stem + ".json")).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
        print(f"{archive.name}: extracted taxonomy, TSV fallback, filters and archive checks passed")


if __name__ == "__main__":
    main()
