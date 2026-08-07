# Requirements Document

## Introduction

Tento dokument definuje požadavky na webovou aplikaci (Chainlit UI + LangGraph agent), která uživateli umožní nahrát zdrojový kód a nechat ho analyzovat na bezpečnostní slabiny. Chování samotného agenta (co a jak kontroluje, jak komunikuje, jaký má výstup) je definováno v `.kiro/steering/` a tento spec se na tyto soubory pouze odkazuje, nepřepisuje je.

## Requirements

### **User Story 1 – Nahrání kódu**

**Jako** uživatel **chci** nahrát soubor s kódem nebo vložit kód jako text
**abych** ho mohl nechat zkontrolovat na bezpečnostní chyby.

**Akceptační kritéria (EARS):**

* WHEN uživatel otevře aplikaci, THE SYSTEM SHALL zobrazit chatové rozhraní s možností nahrát soubor nebo napsat zprávu.
* WHEN uživatel nahraje soubor s podporovanou příponou (.py, .php, .js, .ts, .cpp, .c, .sql), THE SYSTEM SHALL soubor přijmout a zahájit analýzu.
* IF uživatel nahraje nepodporovaný typ souboru, THEN THE SYSTEM SHALL uživatele informovat a nepokračovat v analýze.
* WHEN uživatel vloží kód přímo jako text do chatu, THE SYSTEM SHALL ho zpracovat stejným způsobem jako nahraný soubor.



### **User Story 2 – Analýza kódu**

**Jako** uživatel **chci**, aby agent analyzoval nahraný kód podle
definovaného postupu a znalostní báze **abych** dostal relevantní nálezy.

**Akceptační kritéria:**

* WHEN je soubor přijat, THE SYSTEM SHALL postupovat podle `workflow-postup.md` a `vulnerabilities-db.md`.
* THE SYSTEM SHALL pro podporované jazyky (Python, PHP, JavaScript, C++, SQL) spustit relevantní statické analytické nástroje definované v `tech.md` a výsledek předat LLM k interpretaci.
* WHEN analýza běží, THE SYSTEM SHALL zobrazit uživateli indikaci probíhajícího zpracování (streaming/loading stav).



### **User Story 3 – Zobrazení reportu**

**Jako** uživatel **chci** vidět strukturovaný report nálezů **abych** rychle
pochopil závažnost a umístění problémů.

**Akceptační kritéria:**

* WHEN je analýza dokončena, THE SYSTEM SHALL zobrazit report ve formátu definovaném v `output-format.md`.
* IF nebyly nalezeny žádné problémy, THEN THE SYSTEM SHALL zobrazit zprávu o čistém výsledku (formát dle `output-format.md`, případ B).



### **User Story 4 – Doptávání a kontext**

**Jako** uživatel **chci**, aby se mě agent doptal, pokud je nález nejasný
**abych** mohl upřesnit kontext a snížit počet falešných poplachů.

**Akceptační kritéria:**

* WHEN je nález klasifikován s nízkou jistotou, THE SYSTEM SHALL uživatele doptat podle pravidel v `behaviour-persona.md`.
* THE SYSTEM SHALL pokládat maximálně jednu doplňující otázku najednou.



### **User Story 5 – Vygenerování opraveného kódu**

**Jako** uživatel **chci** si na vyžádání vyžádat opravený kód **abych**
mohl problém rovnou vyřešit.

**Akceptační kritéria:**

* THE SYSTEM SHALL NEVER automaticky generovat opravený kód bez explicitního požadavku uživatele.
* WHEN uživatel o opravu požádá, THE SYSTEM SHALL vrátit opravený kód ve formátu definovaném v `output-format.md`, případ C (changelog + kód).



### **User Story 6 – Volba LLM modelu**

**Jako** uživatel **chci** mít možnost změnit použitý LLM model **abych**
mohl porovnat výsledky různých modelů (např. Claude vs. GPT).

**Akceptační kritéria:**

* THE SYSTEM SHALL nabídnout v UI výběr modelu z předdefinovaného seznamu.
* WHEN uživatel změní model, THE SYSTEM SHALL použít nově vybraný model pro všechny následující zprávy v dané konverzaci.



### **User Story 7 – Vzhled aplikace**

**Jako** uživatel **chci** mít appku s přehledným, tmavým vzhledem podobným
ChatGPT **abych** se v ní rychle orientoval.

**Akceptační kritéria:**

* THE SYSTEM SHALL použít konfiguraci vzhledu definovanou v `.chainlit/config.toml` a `public/theme.json`.
* THE SYSTEM SHALL běžet lokálně bez závislosti na cloudovém nasazení.



### **Mimo rozsah (Out of scope)**

* Automatické nasazení opraveného kódu do produkce.
* Podpora jazyků mimo Python, PHP, JavaScript/TypeScript, C++ a SQL.
* Víceuživatelská autentizace a role (aplikace je určena pro lokální/ jednouživatelské použití v rámci tohoto projektu).





## Glossary

* **LLM** – Large Language Model (velký jazykový model, např. Claude, GPT)
* **Chainlit UI** – Framework pro vytváření chatového rozhraní pro LLM aplikace
* **LangGraph** – Framework pro tvorbu stavových grafů a agentic workflows
* **EARS** – Easy Approach to Requirements Syntax (strukturovaný formát pro zápis požadavků)
* **Statický analytický nástroj** – Nástroj pro analýzu kódu bez jeho spuštění (např. Bandit, Semgrep)
* **Streaming** – Postupné zobrazování výstupu z LLM v reálném čase
* **False positive** – Falešný poplach, chybné označení bezpečného kódu jako nebezpečného
