# Requirements Document

## Introduction

Tento dokument definuje požadavky na webovou aplikaci (Gradio UI + LangGraph agent), která uživateli umožní nahrát zdrojový kód a nechat ho analyzovat na bezpečnostní slabiny. Chování samotného agenta (co a jak kontroluje, jak komunikuje, jaký má výstup) je definováno v `.kiro/steering/` a tento spec se na tyto soubory pouze odkazuje, nepřepisuje je.

## Requirements

### **User Story 1 – Nahrání kódu**

**Jako** uživatel **chci** nahrát soubor s kódem
**abych** ho mohl nechat zkontrolovat na bezpečnostní chyby.

**Akceptační kritéria (EARS):**

* WHEN uživatel otevře aplikaci, THE SYSTEM SHALL zobrazit webové rozhraní se záložkami pro analýzu a vysvětlení nálezů.
* WHEN uživatel nahraje soubor s podporovanou příponou (.py, .php, .js, .ts, .cpp, .c, .sql), THE SYSTEM SHALL soubor přijmout a zahájit analýzu.
* IF uživatel nahraje nepodporovaný typ souboru, THEN THE SYSTEM SHALL uživatele informovat a nepokračovat v analýze.



### **User Story 2 – Analýza kódu**

**Jako** uživatel **chci**, aby agent analyzoval nahraný kód podle
definovaného postupu a znalostní báze **abych** dostal relevantní nálezy.

**Akceptační kritéria:**

* WHEN je soubor přijat, THE SYSTEM SHALL postupovat podle `workflow-postup.md` a `vulnerabilities-db.md`.
* THE SYSTEM SHALL pro podporované jazyky (Python, PHP, JavaScript, C++, SQL) spustit relevantní statické analytické nástroje definované v `tech.md` a výsledek předat LLM k interpretaci.
* WHEN analýza běží, THE SYSTEM SHALL zobrazit uživateli indikaci probíhajícího zpracování (loading stav).



### **User Story 3 – Zobrazení reportu**

**Jako** uživatel **chci** vidět strukturovaný report nálezů **abych** rychle
pochopil závažnost a umístění problémů.

**Akceptační kritéria:**

* WHEN je analýza dokončena, THE SYSTEM SHALL zobrazit report ve formátu definovaném v `output-format.md`.
* IF nebyly nalezeny žádné problémy, THEN THE SYSTEM SHALL zobrazit zprávu o čistém výsledku (formát dle `output-format.md`, případ B).



### **User Story 4 – Vysvětlení nálezu**

**Jako** uživatel **chci** moci požádat o detailní vysvětlení konkrétního nálezu
**abych** lépe pochopil problém a způsob řešení.

**Akceptační kritéria:**

* THE SYSTEM SHALL v reportu nabídnout možnost zadat ID nálezu pro detailní vysvětlení.
* WHEN uživatel zadá ID nálezu, THE SYSTEM SHALL zobrazit rozšířené vysvětlení typu zranitelnosti a postupu řešení.
* THE SYSTEM SHALL vysvětlení poskytovat v souladu s pravidly z `behaviour-persona.md` (technicky, srozumitelně).



### **User Story 5 – Vygenerování opraveného kódu**

**Jako** uživatel **chci** si na vyžádání vyžádat opravený kód **abych**
mohl problém rovnou vyřešit.

**Akceptační kritéria:**

* THE SYSTEM SHALL NEVER automaticky generovat opravený kód bez explicitního požadavku uživatele.
* WHEN uživatel o opravu požádá (například tlačítkem nebo potvrzením), THE SYSTEM SHALL vrátit opravený kód.
* Opravený kód MUSÍ být čitelný a obsahovat vysvětlení provedených změn.



### **User Story 6 – Vzhled aplikace**

**Jako** uživatel **chci** mít appku s přehledným rozhraním
**abych** se v ní rychle orientoval.

**Akceptační kritéria:**

* THE SYSTEM SHALL použít Gradio framework s čistým, moderním vzhledem.
* THE SYSTEM SHALL nabídnout záložkové rozhraní (Analýza souboru / Vysvětlení nálezu / O aplikaci).
* THE SYSTEM SHALL běžet lokálně bez závislosti na cloudovém nasazení.



### **Mimo rozsah (Out of scope)**

* Automatické nasazení opraveného kódu do produkce.
* Podpora jazyků mimo Python, PHP, JavaScript/TypeScript, C++ a SQL.
* Víceuživatelská autentizace a role (aplikace je určena pro lokální/ jednouživatelské použití v rámci tohoto projektu).





## Glossary

* **LLM** – Large Language Model (velký jazykový model, např. Claude, GPT)
* **Gradio** – Framework pro vytváření webových UI pro ML aplikace
* **LangGraph** – Framework pro tvorbu stavových grafů a agentic workflows
* **EARS** – Easy Approach to Requirements Syntax (strukturovaný formát pro zápis požadavků)
* **Statický analytický nástroj** – Nástroj pro analýzu kódu bez jeho spuštění (např. Bandit, Semgrep)
* **False positive** – Falešný poplach, chybné označení bezpečného kódu jako nebezpečného
