# Dayten

Denní přehled nejvýznamnějších světových událostí: každé ráno se stáhnou
zprávy 27 zahraničních redakcí, seskupí se do událostí, seřadí podle
nezávislého pokrytí napříč regiony, shrnou a přeloží do 29 jazyků. Výsledek
je statické JSON API na GitHub Pages, které čte nativní iOS aplikace.

Provoz je zdarma a bez API klíčů: GitHub Actions, GitHub Pages a otevřené
modely (Apache 2.0) spuštěné přímo na runneru přes llama.cpp.

```
RSS 27 redakcí ──► collect   (sběr, filtr, TF-IDF shlukování, pořadí)
                 ──► summarize (Gemma 4 E4B, anglická shrnutí)
                 ──► translate (Hy-MT3 7B, 10 paralelních jobů)
                 ──► publish   (docs/api, commit, Pages) ◄── iOS (SwiftUI, iOS 17+)
```

## Struktura

| Cesta | Obsah |
|---|---|
| `pipeline/svetdnes/` | sběr, shlukování, pořadí, shrnutí, překlady, publikace |
| `pipeline/tests/` | testy (`python -m unittest discover -s tests`) |
| `.github/workflows/daily-report.yml` | denní běh a nasazení Pages |
| `docs/` | GitHub Pages: `api/` generuje pipeline, `privacy.html` zásady ochrany údajů |
| `ios/` | aplikace `SvetDnes.xcodeproj` (bundle `cz.bedigit.dayten`), `Tools/` |

## API

- `api/latest.json`, `api/reports/YYYY-MM-DD.json`, `api/index.json` – anglický základ
- `latest.<lang>.json`, `reports/<date>.<lang>.json`, `index.<lang>.json` – jen texty podle id události
- `summarizer`: `local-llm`, `mixed:x/y`, nebo `extractive`

## Pojistky

- Bez modelu (nebo když shrnutí neprojde kontrolou) má událost jen titulek
  a odkazy na zdroje. Perexy článků se nepřebírají.
- Shrnutí s číslem, které není ve zdrojích, se zahodí. Překlad, který číslo
  ztratí nebo přidá, se zahodí a událost zůstane anglicky.
- `collect` skončí chybou, když funguje méně než 8 zdrojů.
- Plánované běhy GitHub zpožďuje i o hodiny, proto jich je víc za noc;
  běží první, který začne po 3:00 pražského času, ostatní se přeskočí.

## Pipeline lokálně

```bash
cd pipeline                      # Python 3.10+
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests
python -m svetdnes run --out /tmp/api --dry-run
```

Modely: `SVETDNES_SUMMARY_URL` a `SVETDNES_TRANSLATE_URL` míří na
`llama-server` (OpenAI-kompatibilní `/v1`). Bez nich vznikne report jen
s titulky.

## iOS

```bash
open ios/SvetDnes.xcodeproj
python3 ios/Tools/gen_pbxproj.py > ios/SvetDnes.xcodeproj/project.pbxproj   # po přidání souboru
cd ios && swift Tools/MakeIcon.swift .                                      # ikona
python3 ios/Tools/i18n/build_catalog.py /tmp/svd-dd                         # texty, 30 jazyků
```

Vzhled: bento dlaždice, podklad #F2F2F0, uhlí #1E1E1E, limetka #9FCC5E
(na limetce vždy tmavý text). Liquid Glass jen na plovoucí vrstvě.

Screenshoty bez klikání:

```bash
xcrun simctl launch booted cz.bedigit.dayten -skipIntro YES -skipAnimations YES -debugOpenTop YES
```

## Omezení

- Pořadí měří pokrytí, ne objektivní důležitost; málo sledované regiony jsou podhodnocené.
- The Times of Israel blokuje IP GitHubu, v Actions běží 26 z 27 zdrojů.
- Celý běh trvá 40–60 minut (inference na CPU).
