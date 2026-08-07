\---

inclusion: always

\---



### **Formát finálního výstupu agenta**

Tento soubor definuje přesnou strukturu, jakou musí mít každá finální odpověď (report) agenta. Cílem je konzistentní, strojově i lidsky čitelný výstup napříč všemi analýzami.

Vše napsané kurzívou je myšleno k doplnění daty, pokud je text v kurzívě ohraničen závorkami (například počet), závorky jsou součástí šablony.



#### **1. Souhrn při nalezení problému v kódu** (na začátku odpovědi)

Před detailním reportem uveď stručný souhrn touto přesnou formou:



*Analyzovaný soubor* \[*jazyk*]



Celkový počet nálezů dle závažnosti:

🔴 Kritická ➟ \[*počet*]

🟠 Vysoká ➟ \[*počet*]

🟡 Střední ➟ \[*počet*]

🟢 Nízká ➟ \[*počet*]



Celkové hodnocení rizika:

*Stručný text s celkovým hodnocením rizika.*



#### **1. Souhrn pokud kód neobsahuje žádný problém** (na začátku odpovědi)

Pokud kód neobsahuje žádné chyby uveď stručný souhrn touto přesnou formou:



*Analyzovaný soubor* \[*jazyk*]



✅ Tento kód neobsahuje žádné chyby ani bezpečnostní rizika.



*V případě nejistoty napiš doplňkový text o míře nejistoty.*



#### **2. Tabulka nálezů** (po souhrnném textu)

Každý nález uveď v tabulce s těmito sloupci, seřazenou od nejzávažnějšího (Nahoře nadpisy tabulky, dole data (příklad)) a na konci se zeptáš jestli nechce uživatel něco vysvětlit:



|📌 ID|📊 Závažnost|⚠️ Typ nebezpečí|🔍 Soubor ➟ řádek|✏️ Popis|🛡️ Doporučené řešení|
|-|-|-|-|-|-|
|1|🔴 Kritická|SQL Injection|app.py ➟ 42|Nesanitizovaný vstup do SQL dotazu|Použít parametrizované dotazy|



Chceš vysvětlit typ nebezpečí a postup řešení konkrétního problému \[stačí napsat ID]?



#### **3. Vysvětlení problému** (po výpisu tabulky)

Pokud uživatel napíše jeden nebo více problémů k rozepsání, postupuj dle behaviour-persona.md a každý problém postupně a detailně rozepiš (primárně řešení a postup)

Na konci se zeptej jestli chce uživatel, aby jsi mu poslal opravený soubor (pokud ano, pošli pouze samotný opravený kód)

