"""Resolve localized catalogue terms to candidate MCP IDs offline."""
import argparse
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "references/taxonomy"
HIDDEN = {"bu", "gc", "ma", "na", "pa", "se"}


def fold(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                   if not unicodedata.combining(c)).strip()


def rows(name):
    with (ROOT / name).open(encoding="utf-8") as f:
        for line in f:
            yield line.rstrip("\n").split("\t")


def lookup(locale, query=None, code=None, attribute=None, value=None, limit=12, offset=0):
    locales = json.loads((ROOT / "index.json").read_text())["locales"]
    if not re.fullmatch(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{2,8})*", locale):
        raise ValueError("Choose a locale from " + ", ".join(locales))
    available = {item.casefold(): item for item in locales}
    language = locale.split("-")[0].casefold()
    matched = available.get(locale.casefold()) or available.get(language)
    if not matched:
        variants = [item for item in locales if item.split("-")[0].casefold() == language]
        if len(variants) == 1:
            matched = variants[0]
    if not matched:
        raise ValueError("Choose a locale from " + ", ".join(locales))
    locale = matched
    if (not 1 <= limit <= 100 or offset < 0 or (query is not None) == (code is not None)
            or (query is not None and not query.strip()) or (code is not None and not code.strip())):
        raise ValueError("Use one nonempty query or code, limit 1–100 and nonnegative offset")
    if (attribute and not code) or (value is not None and not attribute):
        raise ValueError("A value requires an attribute and an attribute requires a category code")
    tree = {k: (parent, attrs) for k, parent, *attrs in rows("tree.tsv")
            if k.split("-")[0] not in HIDDEN}
    if code and code not in tree:
        raise ValueError("Unknown or unavailable category")
    labels, values = {}, {}
    for tag, key, *rest in rows(locale + ".tsv"):
        if tag == "V":
            if key == attribute:
                values[rest[0]] = rest[1]
        else:
            labels[tag, key] = rest[0]

    def label(tag, key):
        if (tag, key) not in labels:
            raise ValueError(f"Missing {locale} label for {key}; retry with --locale en")
        return labels[tag, key]

    def path(k):
        parts = []
        while k != "-":
            parts.append(label("C", k))
            k = tree[k][0]
        return " > ".join(reversed(parts))

    def page(items):
        return {"locale": locale, "total": len(items), "offset": offset, "results": items[offset:offset + limit]}

    if query:
        term = fold(query)
        matches = [(fold(label), k) for (tag, k), label in labels.items()
                   if tag == "C" and k in tree and term in fold(label)]
        matches.sort(key=lambda pair: (pair[0] != term, not pair[0].startswith(term), pair))
        return page([dict(category_code=k, path=path(k)) for _, k in matches])
    attrs = []
    for key in tree[code][1]:
        aid, _, handle = key.partition(":")
        name = label("X", handle) if handle else label("A", aid)
        attrs.append(dict(attribute_id=aid, label=name))
    result = dict(locale=locale, category_code=code, path=path(code), attributes=attrs)
    if attribute:
        if not any(a["attribute_id"] == attribute for a in attrs):
            raise ValueError("Attribute is not defined for this category")
        term = fold(value or "")
        found = [dict(value_id=k, label=v) for k, v in values.items() if term in fold(v)]
        found.sort(key=lambda item: (fold(item["label"]) != term, item["label"]))
        result["values"] = page(found)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--locale", default="is")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--query", help="substring of a localized category name")
    mode.add_argument("--code", help="category code for attribute lookup")
    parser.add_argument("--attribute", help="list values of this attribute in --code")
    parser.add_argument("--value", help="filter value labels, exact matches first")
    parser.add_argument("--limit", type=int, default=12)
    parser.add_argument("--offset", type=int, default=0)
    args = parser.parse_args()
    if not 1 <= args.limit <= 100 or args.offset < 0 or not (args.query or args.code):
        parser.error("Use a nonempty query or code, limit 1–100 and nonnegative offset")
    if (args.attribute and not args.code) or (args.value and not args.attribute):
        parser.error("--value requires --attribute and --attribute requires --code")
    try:
        print(json.dumps(lookup(**vars(args)), ensure_ascii=False))
    except ValueError as error:
        parser.error(str(error))
