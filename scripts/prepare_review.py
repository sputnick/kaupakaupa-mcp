"""Export review materials from canonical public metadata, without account details."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    manifest = json.loads((ROOT / "plugin.json").read_text())
    metadata = manifest["extensions"]["com.openai"]
    interface, publication = metadata["interface"], metadata["publication"]
    cases = metadata["review"]["test_cases"]
    if len(cases["positive"]) != 5 or len(cases["negative"]) != 3:
        raise ValueError("Review needs five positive and three negative cases")
    output = ROOT / "dist/review"
    output.mkdir(parents=True, exist_ok=True)
    listing = [f"# {interface['displayName']} — listing draft", "",
               "Generated from plugin.json. Local preparation only; publication is pending.", "",
               "## English", "", interface["shortDescription"], "", interface["longDescription"], ""]
    for locale, translation in publication.get("translations", {}).items():
        listing += [f"## {locale}", "", translation["subtitle"], "", translation["description"], ""]
    listing += ["## Public links", ""]
    for field in ("websiteURL", "supportURL", "privacyPolicyURL", "termsOfServiceURL"):
        listing.append(f"- {field}: {interface.get(field, 'UNCONFIRMED — required before submission')}")
    (output / "listing.md").write_text("\n".join(listing) + "\n")
    (output / "review-test-cases.json").write_text(json.dumps(cases, indent=2, ensure_ascii=False) + "\n")
    (output / "release-notes.md").write_text(f"# {manifest['version']}\n\n{publication['release_notes']}\n")
    print(f"Prepared listing, eight review cases and release notes in {output}")


if __name__ == "__main__":
    main()
