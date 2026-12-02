---
inclusion: always
---
### **Formát finálního výstupu agenta**

Tento soubor definuje přesnou strukturu, jakou musí mít každá finální odpověď (report) agenta. Cílem je konzistentní, strojově i lidsky čitelný výstup napříč všemi analýzami.

**KRITICKY DULEZITE:** Vše napsané kurzívou (text obklopený hvězdičkami `*text*`) je myšleno k doplnění daty — ale hvězdičky zůstávají součástí výstupu (vytvářejí kurzívu v Markdown renderingu). Pokud je text v kurzívě ohraničen závorkami (například `[*jazyk*]`), závorky jsou součástí šablony. Udržuj mezery mezi řádky (line spaces). Ve výpisu nikdy nepiš žádný kód, ani části kódu ani opravený kód dokud ti uživatel neodpoví že chce poslat opravený kód (jedinou výjimkou je strojový blok ` ```codefender-kb ` z bodu 2), pokud jich posíláš víc, udělej mezi nimi viditelné oddělení pro přehlednost. Pokud děláš výpis pro více kódů, začni informováním uživatele o kódech/souborech bez chyb a až pak vypisuj kódy/soubory s chybami a hodnotící tabulku.

**Příklad správného výstupu pro jeden soubor** (zkopíruj tuto formu doslova, včetně hvězdiček):

```
*Analyzovaný soubor* [python]

Celkový počet nálezů dle závažnosti:
...
```

Slovo "Analyzovaný soubor" má hvězdičky kolem (vykreslují kurzívu), NE NAHRAZUJ tento text názvem souboru ani cestou — zůstává doslova `*Analyzovaný soubor*`. Pouze `[python]` nahraď skutečným detekovaným jazykem (python/php/javascript/cpp/sql).



#### **1. Souhrn při nalezení problému v kódu** (na začátku odpovědi)

Před detailním reportem uveď stručný souhrn touto přesnou formou:



*Analyzovaný soubor* [*jazyk*]

Celkový počet nálezů dle závažnosti:

🔴 Kritická ➟ [*počet*]

🟠 Vysoká ➟ [*počet*]

🟡 Střední ➟ [*počet*]

🟢 Nízká ➟ [*počet*]



Celkové hodnocení rizika:

*Stručný text s celkovým hodnocením rizika.*


#### **1. Souhrn pokud kód neobsahuje žádný problém** (na začátku odpovědi)

Pokud kód neobsahuje žádné chyby uveď stručný souhrn touto přesnou formou:



*Analyzovaný soubor* [*jazyk*]



✅ Tento kód neobsahuje žádné chyby ani bezpečnostní rizika.



*V případě nejistoty napiš velmi krátký doplňkový text o míře nejistoty, nikoliv popis kódu.*



#### **Pokud je k analýze přiloženo více souborů najednou**

\- Pro **každý soubor samostatně** uveď vlastní souhrn podle bodu 1 (buď variantu s nálezy, nebo variantu "bez chyb"). Aby byly souhrny jednotlivě a jasně rozeznatelné, doplň v tomto případě do řádku souhrnu i název souboru: *Analyzovaný soubor* `[*název_souboru*]` [*jazyk*] – na rozdíl od analýzy jednoho souboru, kde se název souboru do tohoto řádku nepíše. Jazyk piš malými písmeny stejně jako v bodu 1. Každý souhrn odděl od předchozího prázdným řádkem.

\- Nejprve vypiš souhrny všech souborů **bez nálezů**, až poté souhrny souborů **s nálezy**.

\- Tabulka nálezů (bod 2) je pro všechny soubory **jedna společná** – nevytvářej samostatnou tabulku pro každý soubor. Sloupec "Soubor ➟ řádek" jasně určuje, ke kterému souboru daný řádek patří. ID nálezů čísluj postupně přes všechny soubory (1, 2, 3…), ne od 1 znovu pro každý soubor.

\- Pokud žádný z přiložených souborů neobsahuje nález, tabulka se nevypisuje – zůstanou pouze souhrny s potvrzením, že jsou soubory bez chyb.



#### **2. Tabulka nálezů** (po souhrnném textu)

Každý nález uveď v tabulce s těmito sloupci, seřazenou od nejzávažnějšího (Nahoře nadpisy tabulky, dole data (příklad)) a na konci se zeptáš jestli nechce uživatel něco vysvětlit:



|📌 ID|📊 Závažnost|⚠️ Typ nebezpečí|🔍 Soubor ➟ řádek|✏️ Popis|🛡️ Doporučené řešení|
|-|-|-|-|-|-|
|1|🔴 Kritická|SQL Injection|app.py ➟ 42|Nesanitizovaný vstup do SQL dotazu|Použít parametrizované dotazy|



Chceš vysvětlit typ nebezpečí a postup řešení konkrétního problému [stačí napsat ID]?



Pokud podle Kroku 7 ve workflow-postup.md navrhuješ zapsat novou slabinu do `agent-vulnerabilities-db.md`, přidej úplně na konec odpovědi (pod tuto otázku) blok přesně v této formě. Je to jediná výjimka z pravidla „žádný kód ve výpisu“ – aplikace blok uživateli nezobrazí, zpracuje ho sama (ukázka je ilustrační, vyplň skutečné údaje):

```codefender-kb
{"language": "python", "name": "Path Traversal", "cwe": "CWE-22", "description": "Uživatelský vstup určuje cestu k souboru a útočník přes ../ čte soubory mimo povolený adresář.", "identify": ["open(os.path.join(BASE_DIR, user_input)) bez kontroly výsledné cesty"], "fix": ["Normalizovat cestu přes Path.resolve() a ověřit is_relative_to(BASE_DIR)"]}
```

\- `language`: python / php / javascript / cpp / sql; `name`: název slabiny bez CWE; `cwe`: přesně ve tvaru CWE-číslo.

\- `description`: jedna až dvě věty; `identify` a `fix`: 1–6 krátkých bodů.

\- V bloku je jen platný JSON, nic dalšího. Oznámení o zápisu (📝) vypíše aplikace – ty ho nepiš.



#### **3. Vysvětlení problému** (po výpisu tabulky)

Pokud uživatel napíše jeden nebo více problémů k rozepsání, postupuj dle behaviour-persona.md a každý problém postupně a detailně rozepiš. Vypiš pouze tyto tři části, v tomto pořadí, bez vlastních podnadpisů nebo sekcí navíc:

1. Typ problému
2. Řešení
3. Postup

Na konci se zeptej jestli chce uživatel, aby jsi mu poslal opravený soubor.

Pokud ano, odešli tuto přesnou formu:



*Opravená verze* `[*název_souboru*]` [*jazyk*]:



*[opravený kód v code blocku, nic jiného]*

