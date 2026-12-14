"""Offline checks for the client lookup against the distributed taxonomy snapshot."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/kaupakaupa-shopping/scripts"))
from taxonomy import ROOT, lookup
import taxonomy


class TaxonomyTest(unittest.TestCase):
    def test_locales(self):
        index = json.loads((ROOT / "index.json").read_text())
        self.assertEqual(len(index["locales"]), 32)
        for locale in index["locales"]:
            with self.subTest(locale=locale):
                washer = lookup(locale, code="hg-9-8-6")
                self.assertEqual(len(washer["attributes"]), 9)
                self.assertTrue(washer["path"])
                self.assertIn("3141", {a["attribute_id"] for a in washer["attributes"]})

    def test_category_search(self):
        for locale, query in [("is", "þvottavelar"), ("en", "washing machines")]:
            first = lookup(locale, query=query, limit=1)["results"][0]
            self.assertEqual(first["category_code"], "hg-9-8-6")
        labels = {a["label"] for a in lookup("is", code="hg-9-8-6")["attributes"]}
        self.assertIn("Orkunýtniflokkur", labels)
        self.assertIn("Eiginleikar þvottavélar", labels)

    def test_values_and_paging(self):
        args = dict(locale="is", code="aa-8-1", attribute="87")
        self.assertEqual(lookup(**args)["values"]["total"], 131)
        found = lookup(**args, value="43", limit=1)["values"]["results"]
        self.assertEqual(found, [{"value_id": "3040", "label": "43"}])
        self.assertEqual(lookup(**args, value="43", offset=1)["values"]["results"][0]["label"], "43.5")
        self.assertEqual(lookup(**args, value="nonexistent")["values"]["total"], 0)

    def test_invalid_mappings(self):
        for code in ["ma", "na", "bad", "hg-9-8-6"]:
            with self.assertRaises(ValueError):
                lookup("is", code=code, attribute="87")
        with self.assertRaises(ValueError):
            lookup("../is", query="skór")

    def test_regional_locale_and_case(self):
        self.assertEqual(lookup("IS-is", code="aa-8-1")["locale"], "is")
        self.assertEqual(lookup("bg", code="aa-8-1")["locale"], "bg-BG")
        self.assertEqual(lookup("pt-br", code="aa-8-1")["locale"], "pt-BR")
        with self.assertRaises(ValueError):
            lookup("zh", code="aa-8-1")  # Multiple regional translations: choose explicitly.

    def test_invalid_programmatic_input(self):
        for args in [{}, {"query": " "}, {"query": "shoe", "code": "aa-8-1"},
                     {"query": " ", "code": "aa-8-1"}, {"query": "", "code": "aa-8-1"},
                     {"query": "shoe", "code": ""}, {"code": " "},
                     {"code": "aa-8-1", "offset": -1}, {"code": "aa-8-1", "limit": 101},
                     {"query": "shoe", "attribute": "87"}, {"code": "aa-8-1", "value": "43"}]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                lookup("en", **args)

    def test_incomplete_translation_has_actionable_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "index.json").write_text('{"locales":["en","is"]}')
            (root / "tree.tsv").write_text('aa\t-\n')
            (root / "is.tsv").write_text('')
            (root / "en.tsv").write_text('C\taa\tApparel & Accessories\n')
            with patch.object(taxonomy, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "retry with --locale en"):
                    lookup("is", code="aa")
                self.assertEqual(lookup("en", code="aa")["path"], "Apparel & Accessories")


if __name__ == "__main__":
    unittest.main()
