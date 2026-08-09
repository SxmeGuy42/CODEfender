# Implementation Plan: Security Web Agent

## Overview

Tento dokument obsahuje rozpad `design.md` na konkrétní implementační úkoly pro vytvoření Security Web Agent aplikace. Aplikace kombinuje Chainlit UI s LangGraph agentem pro bezpečnostní analýzu kódu, integruje statické analytické nástroje (SAST) s LLM interpretací a poskytuje komplexní analýzu v pěti podporovaných jazycích.

Úkoly se spouští postupně v Kiro ("Start task"); stav každého úkolu se aktualizuje na Not started / In progress / Done.

## Task Dependency Graph

```json
{
  "waves": [
    ["1.1", "1.2", "1.3", "1.4"],
    ["2.1", "2.2", "2.3", "2.4", "2.5", "2.6"],
    ["3.1", "3.2", "3.3", "3.4", "4.1", "4.2", "4.3"],
    ["5.1", "5.2", "5.3"],
    ["6.1", "6.2", "6.3"],
    ["7.1", "7.2"]
  ]
}
```

```mermaid
graph TD
    T1.1[1.1 Inicializovat repozitář a .gitignore]
    T1.2[1.2 Vytvořit requirements.txt a package.json]
    T1.3[1.3 Vytvořit .env.example]
    T1.4[1.4 Ověřit steering soubory]
    
    T2.1[2.1 Definovat agent/state.py]
    T2.2[2.2 Implementovat detect_language uzel]
    T2.3[2.3 Implementovat static_analysis.py]
    T2.4[2.4 Implementovat llm_review.py]
    T2.5[2.5 Spojit uzly do grafu]
    T2.6[2.6 Napojit logiku doptávání]
    
    T3.1[3.1 Vytvořit app.py s Chainlit handlers]
    T3.2[3.2 Implementovat streamování]
    T3.3[3.3 Implementovat model selection]
    T3.4[3.4 Ošetřit chybné vstupy]
    
    T4.1[4.1 Vytvořit .chainlit/config.toml]
    T4.2[4.2 Vytvořit public/theme.json]
    T4.3[4.3 Vytvořit public/stylesheet.css]
    
    T5.1[5.1 Vytvořit test_cases/vulnerable/]
    T5.2[5.2 Vytvořit test_cases/clean/]
    T5.3[5.3 Napsat evaluation skript]
    
    T6.1[6.1 Ověřit report formát]
    T6.2[6.2 Změřit false positive/negative]
    T6.3[6.3 Doladit prompty]
    
    T7.1[7.1 Zaznamenat metriky]
    T7.2[7.2 Security audit]
    
    %% Základní setup dependencies
    T1.1 --> T1.2
    T1.1 --> T1.3
    T1.1 --> T1.4
    
    %% Agent dependencies
    T1.2 --> T2.1
    T1.4 --> T2.1
    T2.1 --> T2.2
    T2.1 --> T2.3
    T2.1 --> T2.4
    T2.2 --> T2.5
    T2.3 --> T2.5
    T2.4 --> T2.5
    T2.5 --> T2.6
    
    %% UI dependencies
    T1.2 --> T3.1
    T1.3 --> T3.1
    T2.6 --> T3.1
    T3.1 --> T3.2
    T3.1 --> T3.3
    T3.1 --> T3.4
    
    %% Vzhled dependencies
    T3.1 --> T4.1
    T4.1 --> T4.2
    T4.2 --> T4.3
    
    %% Testing dependencies
    T1.4 --> T5.1
    T1.4 --> T5.2
    T2.6 --> T5.3
    T3.4 --> T5.3
    T5.1 --> T5.3
    T5.2 --> T5.3
    
    %% Verification dependencies
    T5.3 --> T6.1
    T5.3 --> T6.2
    T6.1 --> T6.3
    T6.2 --> T6.3
    
    %% Documentation dependencies
    T6.3 --> T7.1
    T1.3 --> T7.2
    T6.3 --> T7.2
```

## Tasks

### 1. Základní setup projektu

**Cíl:** Připravit projektovou strukturu, závislosti a konfigurační soubory.

* [ ] **1.1** Inicializovat repozitář, vytvořit `.gitignore` (`.env`, `__pycache__`, `node_modules`, `results/*.csv`).
* [ ] **1.2** Vytvořit `requirements.txt` (gradio, langchain, langgraph, langchain-anthropic, langchain-openai, python-dotenv, bandit, semgrep) a `package.json` (eslint + pluginy).
* [ ] **1.3** Vytvořit konfigurace API klíčů v `agent/graph.py` (konstanty pro ANTHROPIC_API_KEY a OPENAI_API_KEY).
* [ ] **1.4** Ověřit, že `.kiro/steering/` obsahuje všech 7 hotových souborů (product, tech, structure, vulnerabilities-db, workflow-postup, behaviour-persona, output-format) – needitovat je, pouze referencovat.

---

### 2. LangGraph agent – jádro

**Cíl:** Implementovat statový graf agenta s uzly pro detekci jazyka, statickou analýzu a LLM review.

* [ ] **2.1** Definovat `agent/state.py` (kód, jazyk, nálezy SAST, historie).
* [ ] **2.2** Implementovat uzel `detect_language` v `agent/graph.py`.
* [ ] **2.3** Implementovat `agent/tools/static_analysis.py` – volání Bandit (Python), Semgrep (multi-language), ESLint (JS/TS), Cppcheck/Flawfinder (C/C++); jednotný JSON výstup.
* [ ] **2.4** Implementovat `agent/tools/llm_review.py` – sestavení promptu ze steering souborů + výsledků nástrojů + kódu, volání LLM API.
* [ ] **2.5** Spojit uzly do grafu: `detect_language → run_static_tools → llm_interpret_and_format`.
* [ ] **2.6** Napojit logiku doptávání (nízká jistota nálezu → otázka uživateli) podle `behaviour-persona.md`.

---

### 3. Gradio UI

**Cíl:** Vytvořit uživatelské rozhraní pro upload kódu, zobrazení analýzy a vysvětlení nálezů.

* [ ] **3.1** Vytvořit `app_gradio.py` s Gradio Blocks API a záložkami (Analýza souboru, Vysvětlení nálezu, O aplikaci).
* [ ] **3.2** Implementovat funkci `analyze_file_content()` pro zpracování nahraného souboru a volání agenta.
* [ ] **3.3** Implementovat funkci `explain_finding()` pro detailní vysvětlení konkrétního nálezu podle ID.
* [ ] **3.4** Ošetřit nepodporované typy souborů a příliš velké soubory (chybová zpráva bez spuštění analýzy).

---

### 4. Vzhled a konfigurace

**Cíl:** Nastavit vzhled a konfiguraci aplikace.

* [ ] **4.1** Nastavit Gradio téma v `app_gradio.py` (výchozí soft theme).
* [ ] **4.2** Nakonfigurovat port 8080 a localhost v `demo.launch()`.
* [ ] **4.3** (Volitelné) Customize Gradio téma přes `theme` parameter pro specifický barevný vzhled.

---

### 5. Testovací sada

**Cíl:** Připravit testovací datovou sadu a evaluační skript pro měření přesnosti detekce.

* [ ] **5.1** Vytvořit `test_cases/vulnerable/` se soubory pro každý jazyk (Python, PHP, JavaScript, C++, SQL) obsahujícími úmyslné chyby dle `vulnerabilities-db.md`.
* [ ] **5.2** Vytvořit `test_cases/clean/` s ekvivalentními soubory bez chyb.
* [ ] **5.3** Napsat jednoduchý skript pro dávkové spuštění agenta nad `test_cases/` a uložení výsledků do `results/evaluation.csv`.

---

### 6. Ověření a ladění

**Cíl:** Validovat výstupní formát, změřit přesnost a optimalizovat prompty.

* [ ] **6.1** Ověřit, že report odpovídá přesně formátu v `output-format.md` (případy A/B/C).
* [ ] **6.2** Změřit počet false positive/negative na testovací sadě.
* [ ] **6.3** Doladit prompty v `llm_review.py`, pokud přesnost neodpovídá očekávání z `product.md`.

---

### 7. Dokumentace a zhodnocení

**Cíl:** Zaznamenat výsledky, metriky a provést security audit.

* [ ] **7.1** Zaznamenat metriky a zjištění do `docs/` pro fázi 5–6 dlouhodobé práce (přesnost, rychlost, reflexe).
* [ ] **7.2** Zkontrolovat, že žádný citlivý údaj (API klíč) není commitnutý v repozitáři.

---

## Notes

**Klíčové závislosti:**
- Skupina 1 (Setup) musí být dokončena před všemi ostatními skupinami
- Skupina 2 (Agent) závisí na Group 1 a je prerekvizitou pro Group 3 (UI)
- Skupina 5 (Testing) vyžaduje dokončené skupiny 1, 2 a 3
- Skupiny 6 a 7 (Verification & Documentation) jsou finální fáze po implementaci

**Doporučené pořadí:**
1. Dokončit skupinu 1 (Setup)
2. Paralelně pracovat na skupinách 2 (Agent) a 4 (Vzhled)
3. Implementovat skupinu 3 (UI) po dokončení agenta
4. Vytvořit testovací sadu (skupina 5)
5. Provést ověření a ladění (skupina 6)
6. Dokončit dokumentaci (skupina 7)

**Kritické milestones:**
- Po úkolu 2.6: Funkční agent s kompletním flow
- Po úkolu 3.4: Plně funkční UI s error handlingem
- Po úkolu 5.3: Měřitelná přesnost detekce
- Po úkolu 6.3: Optimalizovaný systém připravený k nasazení

