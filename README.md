# Svět dnes

Denní přehled nejvýznamnějších světových událostí: každé ráno se stáhnou
zprávy 27 zahraničních redakcí, seskupí se do událostí, seřadí podle
nezávislého pokrytí napříč regiony a shrnou ve 30 jazycích. Výsledek je statické
JSON API na GitHub Pages, které čte nativní iOS aplikace.

Provoz je zdarma: GitHub Actions (cron), GitHub Pages (hosting) a Google
Gemini API ve free tieru (jeden požadavek denně).

```
RSS 27 redakcí ──► pipeline (Python, GitHub Actions 04:17 UTC)
                    ├─ filtr (sport, kultura, komentáře, placený obsah)
                    ├─ TF-IDF + centroidový clustering → události
                    ├─ skóre: nezávislé hlasy × diverzita regionů × čerstvost
                    ├─ shrnutí EN (1 požadavek) + překlady do 29 jazyků (4 jazyky/požadavek)
                    └─ docs/api/latest.json + latest.<lang>.json, reports/, index(.<lang>).json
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

- Repo: https://github.com/cabydave/search (public – Pages na free účtu jinak nejde)
- Pages: zdroj *GitHub Actions*, API na https://cabydave.github.io/search/api/latest.json
- Ruční běh: `gh workflow run daily-report.yml -R cabydave/search`

Jiný název repa nebo účtu = uprav `ios/SvetDnes/App/AppConfig.swift`.

### Shrnutí a překlady (Gemini, zdarma)

GitHub Models skončil 30. 7. 2026, shrnutí proto jde přes Google Gemini API
(free tier, bez platební karty). Anglický základ je jeden požadavek (všech
10 událostí a úvod najednou), překlady do 29 jazyků po čtyřech na požadavek –
celkem 9 požadavků denně. Když limit dojde, zbylé jazyky aplikace ukáže
anglicky. Články a odkazy jsou jen v základním souboru, jazykové soubory
nesou jen texty, takže repo neroste 30×.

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

### Jazyky

Rozhraní i zprávy ve 30 jazycích (stejná sada jako KdyNaposled a WhereWasI).
Výchozí je jazyk, který vybere iOS; v Nastavení aplikace jde zvlášť zvolit
jazyk zpráv, jazyk rozhraní se mění v Nastavení iOS (jako u aplikací Applu).
Zdrojový jazyk kódu je angličtina; čísla nikdy nejsou uvnitř věty
(„Zdroje: 10“), takže není potřeba skloňování.

Překlady rozhraní: `Tools/i18n/keys.json` (id → anglický klíč) a
`Tools/i18n/<jazyk>.json`. Po buildu:

```bash
python3 Tools/i18n/build_catalog.py /tmp/svd-dd
```

Skript skončí chybou, když v kódu přibude nepřeložený řetězec nebo nesedí
zástupné znaky (`%lld`, `%@`).

Screenshot v jiném jazyce: přidej `-AppleLanguages "(de)" -AppleLocale de_DE`.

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
cd pipeline                      # Python 3.10+ (systémový 3.9 na Macu nestačí)
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests
python -m svetdnes --out /tmp/api --no-ai --dry-run   # jen vypíše žebříček
GEMINI_API_KEY=… python -m svetdnes --out /tmp/api --dry-run   # s AI
```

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
