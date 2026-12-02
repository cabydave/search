# Svět dnes

Denní přehled nejvýznamnějších světových událostí: každé ráno se stáhnou
zprávy 27 zahraničních redakcí, seskupí se do událostí, seřadí podle
nezávislého pokrytí napříč regiony a shrnou česky. Výsledek je statické
JSON API na GitHub Pages, které čte nativní iOS aplikace.

Provoz je zdarma: GitHub Actions (cron), GitHub Pages (hosting) a GitHub
Models (LLM přes `GITHUB_TOKEN`, free tier).

```
RSS 27 redakcí ──► pipeline (Python, GitHub Actions 04:17 UTC)
                    ├─ filtr (sport, kultura, komentáře, placený obsah)
                    ├─ TF-IDF + centroidový clustering → události
                    ├─ skóre: nezávislé hlasy × diverzita regionů × čerstvost
                    ├─ české shrnutí: GitHub Models, fallback extraktivně
                    └─ docs/api/{latest,index}.json + reports/YYYY-MM-DD.json
                                   │
                         GitHub Pages ◄── iOS app (SwiftUI, iOS 17+)
```

## Struktura

| Cesta | Obsah |
|---|---|
| `pipeline/svetdnes/` | sběr, clustering, ranking, shrnutí, publikace |
| `pipeline/tests/` | unit testy (`python -m unittest discover -s tests`) |
| `.github/workflows/daily-report.yml` | denní běh pipeline + nasazení Pages |
| `docs/` | obsah GitHub Pages, `docs/api/` generuje pipeline |
| `ios/` | SwiftUI aplikace, `SvetDnes.xcodeproj` |

## Nasazení

```bash
cd ~/search
git init -b main
git add .
git commit -m "Initial commit"
gh repo create search --public --source . --push
```

1. Repo musí být **public** – GitHub Pages na free účtu jinak nejde.
2. *Settings → Pages → Build and deployment → Source: GitHub Actions.*
3. *Actions → Denní report → Run workflow* (první běh ručně).
4. Ověř `https://cabydave.github.io/search/api/latest.json`.

Jiný název repa nebo účtu = uprav `ios/SvetDnes/App/AppConfig.swift`.

Model se dá změnit bez úprav kódu: *Settings → Secrets and variables →
Actions → Variables →* `SVETDNES_MODEL` (výchozí `openai/gpt-4.1-mini`).

## iOS aplikace

```bash
open ios/SvetDnes.xcodeproj
```

V Xcode nastav Team v *Signing & Capabilities* a spusť. Adresa API je
v `ios/SvetDnes/App/AppConfig.swift`.

- **Dnes** – úvodní přehled + 10 událostí, pull-to-refresh, offline záloha
- **Detail** – shrnutí, proč je to důležité, pokrytí, odkazy na všechny zdroje (Safari v aplikaci), sdílení
- **Archiv** – všechny předchozí dny
- **Nastavení** – lokální ranní upozornění, popis metodiky

## Lokální běh pipeline

```bash
cd pipeline
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests
python -m svetdnes --out /tmp/api --no-ai --dry-run   # jen vypíše žebříček
GITHUB_TOKEN=$(gh auth token) python -m svetdnes --out ../docs/api   # s AI
```

Lokálně s AI je potřeba token s oprávněním `models:read`.

## Omezení, o kterých je dobré vědět

- **Žebříček měří pokrytí, ne „objektivní důležitost“.** Co řeší světová média,
  to vyhrává. Málo sledované regiony a pomalé krize jsou podhodnocené.
- **GitHub Models free tier** má denní limity a GitHub je může změnit. Při
  vyčerpání se report dokončí extraktivně (anglické titulky); nikdy nevypadne.
- **Cron v GitHub Actions** se umí zpozdit i o desítky minut, proto běží 04:17 UTC
  a upozornění v aplikaci je výchozí v 7:00.
- **Některé weby blokují cloudové IP.** Výpadek zdroje je jen varování; když
  funguje méně než 8 zdrojů, report se nezveřejní (`--min-sources-ok`).
- Aplikace zatím nemá ikonu (`Assets.xcassets/AppIcon`).
