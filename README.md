# Svět dnes

Denní přehled nejvýznamnějších světových událostí: každé ráno se stáhnou
zprávy 27 zahraničních redakcí, seskupí se do událostí, seřadí podle
nezávislého pokrytí napříč regiony a shrnou česky. Výsledek je statické
JSON API na GitHub Pages, které čte nativní iOS aplikace.

Provoz je zdarma: GitHub Actions (cron), GitHub Pages (hosting) a Google
Gemini API ve free tieru (jeden požadavek denně).

```
RSS 27 redakcí ──► pipeline (Python, GitHub Actions 04:17 UTC)
                    ├─ filtr (sport, kultura, komentáře, placený obsah)
                    ├─ TF-IDF + centroidový clustering → události
                    ├─ skóre: nezávislé hlasy × diverzita regionů × čerstvost
                    ├─ české shrnutí: Gemini (1 dávka/den), fallback extraktivně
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
| `ios/` | SwiftUI aplikace `SvetDnes.xcodeproj`, `Tools/` (ikona, projekt) |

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

### České shrnutí (Gemini, zdarma)

GitHub Models skončil 30. 7. 2026, shrnutí proto jde přes Google Gemini API
(free tier, bez platební karty). Celý den je **jeden požadavek** – všech
10 událostí a úvod najednou – takže se vejde i do přiškrcených free limitů.

1. Klíč: https://aistudio.google.com/apikey → *Create API key*
2. `gh secret set GEMINI_API_KEY -R cabydave/search` (vloží se klíč)
3. `gh workflow run daily-report.yml -R cabydave/search`

Bez klíče report vzniká dál, jen s původními anglickými titulky. Model se
vybírá automaticky (nejnovější stabilní „flash“); natvrdo ho jde určit
proměnnou `SVETDNES_MODEL` v *Settings → Secrets and variables → Actions*.
Free tier Gemini smí Google používat ke zlepšování modelů – posílají se jen
veřejné titulky a perexy článků, nic osobního.

## iOS aplikace

```bash
open ios/SvetDnes.xcodeproj
```

Tým je nastavený na `AKN6X6J6TD`, minimum iOS 17, Liquid Glass na iOS 26+.
Adresa API je v `ios/SvetDnes/App/AppConfig.swift`.

Projektový soubor se generuje skriptem (nový soubor = přidat do seznamu):

```bash
python3 ios/Tools/gen_pbxproj.py > ios/SvetDnes.xcodeproj/project.pbxproj
```

### Značka

Kruh je svět, tečka na jeho okraji je dnešek – ranní slunce nad obzorem,
ve chvíli kdy vzniká přehled. Stejná geometrie na mřížce 1024 žije
v `Views/Mark.swift` a `Tools/MakeIcon.swift`, takže ikona, splash i uvítací
obrazovka jsou jeden tvar. Ikona (light / dark / tinted):

```bash
cd ios && swift Tools/MakeIcon.swift .
```

Sklo jen na plovoucí vrstvě (tab bar, hlavní tlačítko), obsahové karty jsou
plné plochy jako v Apple News. Písmo systémové, číslice SF Rounded.

### Screenshoty bez klikání

Argumenty spuštění přeskočí intro a otevřou konkrétní obrazovku:

```bash
xcrun simctl launch booted cz.bedigit.svetdnes -skipIntro YES -skipAnimations YES -debugOpenTop YES
xcrun simctl io booted screenshot detail.png
```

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
- **Gemini free tier** má nízké a proměnlivé limity. Při chybě se report
  dokončí extraktivně (anglické titulky); nikdy nevypadne.
- **Cron v GitHub Actions** se umí zpozdit i o desítky minut, proto běží 04:17 UTC
  a upozornění v aplikaci je výchozí v 7:00.
- **Některé weby blokují cloudové IP.** Výpadek zdroje je jen varování; když
  funguje méně než 8 zdrojů, report se nezveřejní (`--min-sources-ok`).
- The Times of Israel blokuje IP GitHubu – v Actions běží 26 z 27 zdrojů.
