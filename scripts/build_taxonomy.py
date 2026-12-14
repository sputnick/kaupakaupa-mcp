"""Generate the multilingual skill reference from a local product-taxonomy checkout."""
import argparse
import hashlib
import json
import shutil
import tempfile
from pathlib import Path

DEST = Path(__file__).resolve().parents[1] / "skills/kaupakaupa-shopping/references/taxonomy"


def short(gid):
    return gid.rsplit("/", 1)[-1] if gid else ""


def load(source, locale, version):
    def read(name):
        data = json.loads((source / "dist" / locale / (name + ".json")).read_bytes())
        if data["version"] != version:
            raise ValueError(f"Version mismatch in {locale}/{name}")
        return data

    labels, links, parents = {}, {}, {}

    def add(key, label):
        clean = " ".join(label.split())
        if not clean or labels.setdefault(key, clean) != clean:
            raise ValueError(f"Invalid label for {locale}/{key}")

    for a in read("attributes")["attributes"]:
        aid = short(a["id"])
        add(("A", aid), a["name"])
        for extra in a["extended_attributes"]:
            add(("X", extra["handle"]), extra["name"])
        for v in a["values"]:
            add(("V", aid, short(v["id"])), v["name"])
    for group in read("categories")["verticals"]:
        for c in group["categories"]:
            code = short(c["id"])
            add(("C", code), c["name"])
            parents[code] = short(c["parent_id"]) or "-"
            attrs = []
            for a in c["attributes"]:
                aid = short(a["id"])
                if ("A", aid) not in labels:
                    raise ValueError(f"Unknown attribute {aid}")
                if a["extended"]:
                    add(("X", a["handle"]), a["name"])
                    aid += ":" + a["handle"]
                attrs.append(aid)
            links[code] = sorted(attrs)
    for code, parent in parents.items():
        if parent != "-" and parent not in parents:
            raise ValueError(f"Missing parent for {code}")
    return labels, {k: (parents[k], *links[k]) for k in parents}


def write_rows(path, rows):
    with path.open("w", encoding="utf-8", newline="\n") as out:
        for row in rows:
            out.write("\t".join(row) + "\n")


def generate(source, target):
    version = (source / "VERSION").read_text().strip()
    locales = sorted(p.name for p in (source / "dist").iterdir()
                     if not p.is_symlink() and (p / "categories.json").is_file())
    if not {"is", "en"} <= set(locales):
        raise ValueError("Missing Icelandic or English taxonomy")
    canonical, tree = load(source, "en", version)
    keys = sorted(canonical)
    write_rows(target / "tree.tsv", ((k, *tree[k]) for k in sorted(tree)))
    for locale in locales:
        labels, local_tree = (canonical, tree) if locale == "en" else load(source, locale, version)
        if labels.keys() != canonical.keys() or tree != local_tree:
            raise ValueError(f"Inconsistent IDs or category links in {locale}: {list(labels.keys() ^ canonical.keys())[:4]}")
        write_rows(target / (locale + ".tsv"), ((*k, labels[k]) for k in keys))
    shutil.copyfile(source / "LICENSE", target / "LICENSE")
    manifest = dict(version=version, locales=locales,
                    counts={tag: sum(k[0] == tag for k in keys) for tag in "CAVX"},
                    sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(target.iterdir())})
    (target / "index.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(version, len(locales), manifest["counts"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        generate(args.source, Path(temp))
        DEST.mkdir(exist_ok=True)
        for p in Path(temp).iterdir():
            shutil.copyfile(p, DEST / p.name)
