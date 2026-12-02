---
inclusion: always
---

# **Agent – Databáze nových bezpečnostních slabin**

Tento soubor slouží jako **doplňující databáze** pro AI agenta. Obsahuje **nové a dosud nezapsané bezpečnostní slabiny**, které agent během analýzy kódu objeví, ale které nejsou katalogizovány v hlavním souboru `vulnerabilities-db.md`. Agent je navrhuje, zapisuje je aplikace CODEfender po potvrzení uživatelem. Z obou databází čte i lokální (offline) model.

**Účel:**
- Sbírka nových/neobvyklých zranitelností nalezených agentem
- Pokyn pro uživatele, jaké slabiny přidat do hlavní databáze
- Evoluce znalostní báze v čase

**Formát:**
- Nové slabiny se zapisují stejným formátem jako v `vulnerabilities-db.md` (pod příslušný jazyk)
- Každá nová slabina je **označena komentářem** `[NOVÁ - <datum>]` (např. `[NOVÁ - 2026-11-10]`)
- Při přidání do hlavní databáze se záznam z tohoto souboru **smaže**

---

## **Pravidla pro agenta**

1. **Návrh POUZE nových slabin** – Pouze ty, které:
   - nejsou v `vulnerabilities-db.md`
   - nejsou již v `agent-vulnerabilities-db.md`
   - agent s vysokou/střední jistotou identifikoval

2. **Agent do souboru nezapisuje.** Na konec odpovědi přidá blok ` ```codefender-kb ` s JSON návrhem (formát je v `output-format.md`, bod 2). Aplikace CODEfender blok z odpovědi odstraní, ověří ho (jazyk, CWE, délky, duplicity v obou databázích), nechá zápis potvrdit uživatelem a zapíše ho v tomto tvaru:
   ```markdown
   #### **N. [Název slabiny] (CWE-XXX)** [NOVÁ - YYYY-MM-DD]

   **Popis:** [Stručný popis problému]
   **Jak identifikovat:** [Příklady v kódu]
   **Jak vyřešit:** [Konkrétní řešení]
   ```

3. **Umístění v souboru** (zajistí aplikace):
   - Nová slabina se přidá **pod příslušný jazyk** (PYTHON, PHP, JAVASCRIPT, C++, SQL)
   - Pokud jazyk chybí, vytvoří se nová sekce

4. **Návrh je nepovinný** – agent navrhuje jen při vysoké nebo střední jistotě (viz Krok 7 ve `workflow-postup.md`).

5. **Číslování** – číslo `N` dopočítá aplikace: navazuje na poslední číslo daného jazyka ve `vulnerabilities-db.md` a v tomto souboru.

---

## **PYTHON**

*(Budou přidány nové slabiny, které agent během analýz objeví)*

## **PHP**

*(Budou přidány nové slabiny, které agent během analýz objeví)*

## **JAVASCRIPT / NODE.JS**

*(Budou přidány nové slabiny, které agent během analýz objeví)*

## **C++**

*(Budou přidány nové slabiny, které agent během analýz objeví)*

## **SQL**

*(Budou přidány nové slabiny, které agent během analýz objeví)*

---

## **Příklad – Jak vypadá zapsaná slabina**

Ukázka je pouze ilustrační a **nepočítá se jako zapsaný záznam** – Path Traversal se do sekce PYTHON zapisuje normálně, pokud ho agent v kódu najde. Python ve `vulnerabilities-db.md` končí číslem 10, proto ukázka začíná číslem 11.

```markdown
## **PYTHON**

#### **11. Path Traversal (CWE-22)** [NOVÁ - 2026-11-10]

**Popis:** Uživatelský vstup určuje cestu k souboru, takže útočník přes `../` čte nebo přepisuje soubory mimo povolený adresář.
**Jak identifikovat:**
* `open(os.path.join(BASE_DIR, user_input))` bez kontroly výsledné cesty
* `send_file()` / `FileResponse()` s názvem souboru převzatým z requestu
* `tarfile.extractall()` / `zipfile.extractall()` nad nedůvěryhodným archivem (Zip Slip)

**Jak vyřešit:**
* Normalizovat cestu přes `Path(BASE_DIR, name).resolve()` a ověřit, že leží uvnitř `BASE_DIR` (`is_relative_to()`)
* Whitelistovat povolené názvy souborů, případně místo cest používat ID
* U `tarfile` použít `extractall(filter="data")`, u ZIP archivů ověřit cestu každé položky před rozbalením
```

---

## **Poznámka pro uživatele**

Kontroluj pravidelně tento soubor. Když se rozhodneš novou slabinu zahrnout do hlavní databáze (`vulnerabilities-db.md`):
1. Zkopíruj záznam do `vulnerabilities-db.md` pod příslušný jazyk
2. Odstraň `[NOVÁ - datum]` značku
3. Smaž záznam z tohoto souboru

Tímto způsobem se znalostní báze evolučně rozrůstá.
