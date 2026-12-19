# North & South: Határháború

**Körökre osztott hadjárat és valós idejű csaták egy kitalált határvidéken, 1861-ben. Egyetlen Python-fájl, minden grafika, hang és zene kódból generálva. Windowson és macOS-en is fut.**

[Letöltés (North_and_South.exe)](https://github.com/benedeksebok/north_and_south/releases/)

![Kezdőképernyő](screenshots/North_and_South_screenshot_001.png)

> **English summary:** A Hungarian-language strategy/action game inspired by the 16-bit classics of the late '80s. Lead the *Blue Alliance* or the *Grey League* across a fictional 16-province frontier: move armies on a turn-based campaign map, then fight real-time battles with infantry, cavalry and artillery, and chase down supply wagons in a side-scrolling mini-game. The whole game is a single Python file built on `pygame-ce`. All art, sound effects and the period-style march music are generated procedurally at startup, so there are no asset files. Runs on Windows and macOS.

---

## Tartalom

- [Jellemzők](#jellemzők)
- [Képernyőképek](#képernyőképek)
- [Telepítés és indítás](#telepítés-és-indítás)
- [Windowsos .exe készítése](#windowsos-exe-készítése)
- [macOS-es .app készítése](#macos-es-app-készítése)
- [A játék menete](#a-játék-menete)
- [Irányítás](#irányítás)
- [Mentés és beállítások](#mentés-és-beállítások)
- [Technikai háttér](#technikai-háttér)
- [A projekt felépítése](#a-projekt-felépítése)
- [Jogi megjegyzés](#jogi-megjegyzés)

---

## Jellemzők

- **Két kitalált frakció:** a *Kék Szövetség* az északi erdők és dombok ura, a *Szürke Liga* a déli síkságok és mocsarak népe.
- **Hadjárati térkép:** 16 tartomány, vasútvonalak és állomások, folyók, hegyek, mocsarak. Festett hatású, nagy felbontású térkép, amely tetszőlegesen nagyítható és görgethető.
- **Valós idejű csaták:** gyalogság, lovasság és tüzérség, terepfüggő csatamezővel (síkság, erdő, dombvidék, mocsár, télen hó). Modern stratégiajátékos irányítás: keretes kijelölés, csoportok, támadó mozgás, roham, szünet és gyorsítás.
- **Hangulatos csatatér:** a katonák lábnyomot, a lovak patanyomot, az ágyúk keréknyomot hagynak a talajon, a lövéseket gomolygó lőporfüst kíséri.
- **Szekérüldözés minijáték:** ha elfoglalsz egy ellenséges vasútállomást, üldözőbe veheted a menekülő ellátmányszekeret.
- **Korabeli hangzás:** eredeti, sípos-dobos és rezesbandás induló, elöltöltős puska, ágyúdörgés, kardcsattogás és kürtjelek. Minden hang kódból szintetizálva.
- **Modern kezelőfelület:** arany-sötétkék panelek, billentyűtippek, súgó (F1), tűrhetően skálázódó felület bármilyen ablakméretben, teljes képernyős mód.
- **Egyetlen fájl:** nincs szükség külső képekre vagy hangfájlokra. Csak a `pygame-ce` csomag kell.

---

## Képernyőképek

### Kezdőképernyő
A háttérben a hadjárati térkép úszik, menetelő csapatokkal és tüzelő ágyúkkal.

![Kezdőképernyő](screenshots/North_and_South_screenshot_001.png)

### Új hadjárat: oldal és nehézség választása
![Oldalválasztás](screenshots/North_and_South_screenshot_002.png)

### Hadjárati térkép
Tartományok, vasútvonalak, fővárosok és a két fél seregei. Fent a kincstár, a dátum és a terület aránya látható.

![Hadjárati térkép](screenshots/North_and_South_screenshot_003.png)

### Szekérüldözés
Oldalnézetes minijáték többrétegű, festett tájjal és pixelgrafikás szereplőkkel.

![Szekérüldözés](screenshots/North_and_South_screenshot_004.png)

---

## Telepítés és indítás

**Követelmények:** Python 3.10 vagy újabb és a `pygame-ce` csomag. Python 3.14 és pygame-ce 2.5.8 alatt teszteltük, Windows 10 és macOS 27 (Apple Silicon) rendszeren.

**Windows:**

```bash
pip install -r requirements.txt
python North_and_South.py
```

**macOS:**

```bash
python3 -m pip install -r requirements.txt
python3 North_and_South.py
```

A `requirements.txt` helyett közvetlenül is telepítheted a csomagot: `pip install pygame-ce` (macOS-en `python3 -m pip install pygame-ce`).

> A sima `pygame` csomag helyett a **`pygame-ce`** (Community Edition) kell. Ha mindkettő telepítve van, ütközhetnek: ilyenkor távolítsd el a sima `pygame`-et (`pip uninstall pygame`).

Az első indításkor a játék kb. 4 másodperc alatt megrajzolja a HD térképet (töltésjelző sáv mutatja). A zenét és a ritkábban használt hangokat a háttérben állítja elő, ezért a zene kb. 3 másodperccel a kezdőképernyő megjelenése után indul.

---

## Windowsos .exe készítése

Önálló, telepítést nem igénylő `.exe` a [PyInstaller](https://pyinstaller.org/) segítségével készíthető:

```bash
py -m pip install pyinstaller
py -m PyInstaller --onefile --windowed --clean --icon=North_and_South.ico North_and_South.py
```

Az eredmény a `dist/North_and_South.exe` fájl, amely Python nélkül is fut.

> Tipp: a kész `.exe`-t érdemes **GitHub Release**-ként közzétenni, nem a tárolóba feltölteni. A `.gitignore` ezért kihagyja a `build/` és `dist/` mappát.

---

## macOS-es .app készítése

Az alkalmazást macOS-en kell elkészíteni, mert a PyInstaller mindig csak arra a rendszerre épít, amelyen fut:

```bash
python3 -m pip install -r requirements.txt pyinstaller pillow
python3 -m PyInstaller --windowed --clean --icon=North_and_South.ico North_and_South.py
```

Az eredmény a `dist/North_and_South.app`, amely Python nélkül is fut. A `pillow` csomag az `.ico` ikon átalakításához kell.

> Az így készült alkalmazás nincs Apple fejlesztői tanúsítvánnyal aláírva. Ha letöltött példányt indítasz, a macOS első alkalommal letilthatja: ilyenkor a **Rendszerbeállítások → Adatvédelem és biztonság** oldalon engedélyezheted a megnyitását.

---

## A játék menete

### A cél
**Foglald el az ellenfél fővárosát**, mielőtt ő foglalná el a tiéd. A Kék Szövetség fővárosa **Fagyvár**, a Szürke Ligáé **Porvár**.

### A hadjárat
- A játék körökre osztott, egy kör egy hónap (a hadjárat 1861 tavaszán kezdődik). A **december–február** közötti hónapok télnek számítanak: havas térkép és havas csatamezők.
- Egy körben minden sereged egyszer léphet egy **szomszédos** tartományba. Ha saját sereg áll ott, a két sereg egyesül. Ha ellenséges, csata következik. Ha üres ellenséges tartományba lépsz, elfoglalod.
- **Jövedelem** minden kör végén, tartományonként:

  | Tartomány | Arany / hónap |
  |---|---|
  | Alap | +1 |
  | Vasútállomás | +1 |
  | Főváros | +2 |

- **Toborzás** (T): az új egységek a fővárosodban álló sereghez csatlakoznak.

  | Egység | Mennyiség | Ár |
  |---|---|---|
  | Gyalogság | +3 | 8 arany |
  | Lovasság | +2 | 10 arany |
  | Tüzérség | +1 | 12 arany |

- Egy sereg legfeljebb **16 gyalogost, 8 lovast és 4 ágyút** foglalhat magában.
- Minden 4. körben **önkéntesek** érkeznek mindkét fővárosba (+2 gyalogos).

### Csaták
Amikor két sereg összecsap, két lehetőséged van:

- **Csatába! / Védekezés!**: te irányítod a csatát valós időben.
- **Gyors döntés**: a gép azonnal eldönti az eredményt. A párbeszédablak előre megmutatja a becsült győzelmi esélyt.

Az egységtípusok:

| Egység | Erősség | Gyengeség |
|---|---|---|
| **Gyalogság** | Messziről tüzel, a sereg gerince | Lassú újratöltés, lassú mozgás |
| **Lovasság** | Gyors, közelharcban nagyon erős, ágyúk ellen ideális | Tűz alatt sebezhető |
| **Tüzérség** | Nagy hatótáv, a gránát több egységet is sebez | Túl közelre nem tud lőni, lassú, közelharcban gyenge |

- A fák mögött álló egységeket nehezebb eltalálni. Mocsárban és télen lassabb a mozgás.
- **Visszavonulás** (R, kétszer megnyomva): elhagyod a csatateret, de a sereged kb. 30%-a odavész, és a csata vereségnek számít.
- Ha a védő veszít, egy szomszédos saját tartományba vonul vissza. Ha be van kerítve, megadja magát.

### Szekérüldözés
Ha **ellenséges vasútállomást** foglalsz el, egy ellátmányszekér menekül el onnan. Ha üldözőbe veszed, **35 másodperced** van utolérni, mielőtt eléri a hegyeket. Ha elkapod, **14–22 arany** zsákmányt kapsz.

- Vágta nélkül lassabb vagy a szekérnél, de a vágta fogyasztja a ló erejét. Vágtázz szakaszosan, és hagyd visszatöltődni az erőt.
- Ugord át az akadályokat (kerítés, szikla, farönk és a szekérről lehulló hordók). Ha nekiütközöl, a ló megbotlik, és sokat lassul.

### Nehézség

| Fokozat | Hatás |
|---|---|
| Könnyű | Az ellenfél 20%-kal kevesebb aranyat kap |
| Normál | Kiegyenlített hadjárat |
| Nehéz | Az ellenfél 35%-kal több aranyat kap |

---

## Irányítás

### Általános

| Billentyű | Funkció |
|---|---|
| F1 | Súgó (a játékban elérhető összes gyorsbillentyű) |
| F11 | Teljes képernyő be/ki |
| M | Zene be/ki |
| Esc | Menü / vissza |

### Hadjárati térkép

| Billentyű / egér | Funkció |
|---|---|
| Bal klikk | Sereg kijelölése |
| Jobb klikk vagy húzás | Mozgás a kiemelt szomszédos tartományba |
| Tab | Következő mozgásra kész sereg |
| T | Toborzás |
| Enter | Kör vége |
| Görgő, + / − | Nagyítás a kurzor felé |
| WASD / nyilak, jobb vagy középső húzás | Kamera mozgatása |
| Home | Teljes térkép |
| F5 | Mentés |

### Csata

| Billentyű / egér | Funkció |
|---|---|
| Bal klikk / bal húzás | Kijelölés / keretes kijelölés |
| Dupla klikk, Ctrl+klikk | Az összes azonos típusú egység kijelölése |
| 1 / 2 / 3 · 4 | Gyalogság / lovasság / tüzérség · mind |
| Jobb klikk | Mozgás, illetve támadás, ha ellenséges egységre kattintasz |
| A, majd klikk (vagy Shift + jobb klikk) | Támadó mozgás: menet a célpontig, útközben harcolva |
| Nyilak | A kijelölt egységek közvetlen irányítása |
| Szóköz | Roham: a kijelöltek a legközelebbi ellenségre támadnak |
| H | Állj: megállnak, és helyben tüzelnek |
| Ctrl + 5–9 · 5–9 | Csoport mentése · előhívása |
| P · F · R | Szünet · sebesség (1× / 2×) · visszavonulás |
| Jobb húzás, minitérkép | Kamera |

A csata elején a játék minden saját egységet kijelöl.

### Szekérüldözés

| Billentyű / egér | Funkció |
|---|---|
| Jobbra nyíl / D / jobb egérgomb (nyomva tartva) | Vágta (fogyasztja a ló erejét) |
| Szóköz / Fel nyíl / W / bal egérgomb | Ugrás. Földet érés előtt megnyomva előjegyezhető. |
| Esc | Feladás |

---

## Mentés és beállítások

- A hadjárat **minden kör elején automatikusan mentődik**, és a menüből vagy az **F5** billentyűvel kézzel is menthetsz. A kezdőképernyőn ilyenkor megjelenik a **Folytatás** gomb. A hadjárat végén a mentés törlődik.
- A **Beállítások** menüben állítható a zene és az effektek hangereje, a teljes képernyős mód, a kamera mozgatása a képernyő szélén, és a billentyűtippek megjelenítése.

A fájlok a játék mellé kerülnek:

| Fájl | Tartalom |
|---|---|
| `North_and_South_save.json` | Hadjárat-mentés |
| `North_and_South_settings.json` | Beállítások |

---

## Technikai háttér

- **Nyelv és könyvtár:** Python, [pygame-ce](https://pyga.me/). Más függőség nincs, numpy sem kell.
- **Procedurális grafika:** minden kép kódból rajzolódik:
  - a térkép tartományai zajjal torzított Voronoi-cellák;
  - a figurák négyszeres élsimítással rajzolt vektoros sprite-ok;
  - a szekérüldözés szereplői pixelgrafikásak;
  - a tájképek többrétegű, ismétlődő (parallax) hátterek.
- **Procedurális hang:** az effekteket és a zenét saját, hullámtáblás szintetizátor állítja elő indításkor:
  - a zene sípból, kornettből, tubából, kürtökből, pergő- és nagydobból, cintányérból és teremvisszhangból áll;
  - a puska-, ágyú- és kardhangok szűrt zajból és rezonanciákból készülnek, visszhanggal.
- **Felépítés rétegekben**, egyetlen fájlon belül:
  1. **Játékmotor:** hadjárat, csatalogika, mesterséges intelligencia, szekérüldözés (320×200-as logikai felbontás).
  2. **Modern kezelőfelület:** kamera, panelek, párbeszédablakok, mentés, beállítások, modern csatairányítás.
  3. **HD réteg:** nagy felbontású térkép és figurák, kezdő- és záróképernyő, korabeli hangzás, HD szekérüldözés.

  A felsőbb rétegek öröklődéssel bővítik az alsóbbakat, és a fájl végén „bekötik” magukat a motorba.

---

## A projekt felépítése

```
North & South/
├── North_and_South.py        # a teljes játék (egyetlen fájl)
├── North_and_South.ico       # ikon a Windowsos és a macOS-es buildhez
├── North_and_South.spec      # PyInstaller build-beállítások
├── build.txt                 # a build parancsai
├── requirements.txt          # Python-függőség (pygame-ce)
├── screenshots/              # képernyőképek a README-hez
│   ├── North_and_South_screenshot_001.png
│   ├── North_and_South_screenshot_002.png
│   ├── North_and_South_screenshot_003.png
│   └── North_and_South_screenshot_004.png
└── README.md
```

---

## Jogi megjegyzés

Ez egy **nem hivatalos, rajongói projekt**, amelyet az 1989-es *North & South* című játék ihletett. **Nem áll kapcsolatban** az eredeti játék készítőivel, kiadóival vagy jogtulajdonosaival. A játék a saját, kitalált világát használja (frakciók, tartományok, térkép), és minden grafikája, hangja és zenéje eredeti, kódból generált tartalom. Az eredeti játék semmilyen anyagát nem tartalmazza.
