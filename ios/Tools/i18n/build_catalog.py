#!/usr/bin/env python3
"""Složí SvetDnes/Resources/Localizable.xcstrings z Tools/i18n/*.json.

    python3 Tools/i18n/build_catalog.py /tmp/svd-dd

keys.json   id → anglický klíč (přesně jak je v kódu)
<lang>.json id → překlad

Po buildu porovná klíče, které vytáhl kompilátor (.stringsdata), s tím, co je
přeložené. Chybějící klíč, chybějící jazyk nebo nesedící zástupné znaky
(%lld, %@) = nenulový návrat, takže nový řetězec nemůže tiše odjet jen anglicky.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
I18N = ROOT / "Tools" / "i18n"
CATALOG = ROOT / "SvetDnes" / "Resources" / "Localizable.xcstrings"
DERIVED = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/svd-dd")

LANGS = ["cs", "sk", "pl", "hu", "ro", "de", "fr", "es", "pt-BR", "it", "nl", "sv", "da", "nb", "fi",
         "ru", "uk", "tr", "el", "ja", "ko", "zh-Hans", "zh-Hant", "ar", "he", "hi", "id", "th", "vi"]
SPEC = re.compile(r"%(?:\d+\$)?(?:lld|ld|d|@|f|\.\d+f)")


def specs(text: str) -> list[str]:
    return sorted(re.sub(r"\d+\$", "", s) for s in SPEC.findall(text))


def extracted_keys() -> set[str]:
    keys = set()
    for f in DERIVED.rglob("*.stringsdata"):
        if "Tests" in str(f):
            continue
        try:
            data = json.loads(f.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        for entries in (data.get("tables") or {}).values():
            for entry in entries:
                if isinstance(entry, dict) and entry.get("key"):
                    keys.add(entry["key"])
    return keys


def main() -> int:
    keys = json.loads((I18N / "keys.json").read_text())
    by_english = {english: kid for kid, english in keys.items()}
    errors: list[str] = []

    tables = {}
    for lang in LANGS:
        path = I18N / f"{lang}.json"
        if not path.exists():
            errors.append(f"chybí soubor {path.name}")
            continue
        table = json.loads(path.read_text())
        for kid, english in keys.items():
            if kid not in table:
                errors.append(f"{lang}: chybí {kid}")
            elif specs(table[kid]) != specs(english):
                errors.append(f"{lang}: {kid} má {specs(table[kid])}, čeká se {specs(english)}")
        for kid in table.keys() - keys.keys():
            errors.append(f"{lang}: neznámé id {kid}")
        tables[lang] = table

    found = extracted_keys()
    if not found:
        errors.append(f"v {DERIVED} nejsou žádné .stringsdata – nejdřív build")
    for key in sorted(found - by_english.keys()):
        errors.append(f"nepřeložený klíč z kódu: {json.dumps(key, ensure_ascii=False)}")
    unused = sorted(by_english.keys() - found) if found else []

    strings = {}
    for english, kid in sorted(by_english.items()):
        if found and english not in found:
            continue
        strings[english] = {
            "extractionState": "manual",
            "localizations": {
                lang: {"stringUnit": {"state": "translated", "value": tables[lang][kid]}}
                for lang in LANGS if lang in tables and kid in tables[lang]
            },
        }
    CATALOG.write_text(json.dumps({"sourceLanguage": "en", "strings": strings, "version": "1.0"},
                                  ensure_ascii=False, indent=2) + "\n")

    for e in errors:
        print("CHYBA:", e)
    for u in unused:
        print("nepoužité (v kódu už není):", json.dumps(u, ensure_ascii=False))
    print(f"{len(strings)} klíčů × {len(LANGS)} jazyků → {CATALOG.relative_to(ROOT)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
