# 🔄 Tok dat v CODEfender

Tento dokument vizualizuje, jak data prochází systémem a kde se používají steering files.

---

## 📊 Hlavní tok analýzy

```
┌─────────────────────────────────────────────────────────────┐
│                  1. Uživatel nahraje soubor                 │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│          app_gradio.py: analyze_file_content()              │
│  ┌────────────────────────────────────────────────────┐     │
│  │ • Načte obsah souboru                              │     │
│  │ • Detekuje název a příponu                         │     │
│  └────────────────────────────────────────────────────┘     │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│            agent/graph.py: analyze_code()                   │
│  ┌────────────────────────────────────────────────────┐     │
│  │ Vytvoří počáteční stav (AgentState)                │     │
│  │ Spustí LangGraph workflow                          │     │
│  └────────────────────────────────────────────────────┘     │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
         ┌───────────────────────────────────────┐
         │   LANGGRAPH WORKFLOW (4 kroky)        │
         └───────────────┬───────────────────────┘
                         │
                         │
    ┌────────────────────┼────────────────────┐
    │                    │                    │
    ▼                    ▼                    ▼
╔═══════════╗      ╔═══════════╗      ╔═══════════╗
║  Krok 1   ║      ║  Krok 2   ║      ║  Krok 3   ║
║ Identif.  ║──────║  Static   ║──────║    LLM    ║
║ kontextu  ║      ║ Analysis  ║      ║  Review   ║
╚═══════════╝      ╚═══════════╝      ╚═════╤═════╝
                                             │
                                             │ 🔑 POUŽÍVÁ
                                             │    STEERING FILES
                                             ▼
                         ┌──────────────────────────────────┐
                         │   agent/steering_loader.py       │
                         │  ┌──────────────────────────┐    │
                         │  │ load_steering_files()    │    │
                         │  │   │                      │    │
                         │  │   ├─ behaviour-persona   │    │
                         │  │   ├─ workflow-postup     │    │
                         │  │   ├─ vulnerabilities-db  │    │
                         │  │   └─ output-format       │    │
                         │  │                          │    │
                         │  │ build_system_prompt()    │    │
                         │  │   ↓                      │    │
                         │  │ Kompletní system prompt  │    │
                         │  └──────────────────────────┘    │
                         └────────────────┬─────────────────┘
                                          │
                                          ▼
                         ┌──────────────────────────────────┐
                         │ agent/tools/llm_review.py        │
                         │  ┌──────────────────────────┐    │
                         │  │ create_analysis_prompt() │    │
                         │  │   │                      │    │
                         │  │   ├─ System prompt       │    │
                         │  │   ├─ Kód k analýze       │    │
                         │  │   └─ SAST nálezy         │    │
                         │  └──────────────────────────┘    │
                         └────────────────┬─────────────────┘
                                          │
                                          ▼
                                   ┌─────────────┐
                                   │     LLM     │
                                   │   (Claude)  │
                                   │   (GPT-4)   │
                                   └──────┬──────┘
                                          │
                                          ▼
                         ┌──────────────────────────────────┐
                         │  LLM Response (nálezy)           │
                         └────────────────┬─────────────────┘
                                          │
                                          │
    ┌─────────────────────────────────────┘
    │
    ▼
╔═══════════╗
║  Krok 4   ║
║ Generate  ║  🔑 POUŽÍVÁ output-format.md
║  Report   ║
╚═════╤═════╝
      │
      │
      ▼
┌─────────────────────────────────────────────────────────────┐
│           agent/graph.py: generate_report_node()            │
│  ┌────────────────────────────────────────────────────┐     │
│  │ 1. Spočítá nálezy podle závažnosti                 │     │
│  │ 2. Vytvoří souhrn (podle output-format.md)         │     │
│  │ 3. Vygeneruje tabulku (podle output-format.md)     │     │
│  │ 4. Přidá výzvu k vysvětlení                        │     │
│  └────────────────────────────────────────────────────┘     │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                     Výsledný report                         │
│  ┌────────────────────────────────────────────────────┐     │
│  │ **soubor.py** [python]                             │     │
│  │                                                     │     │
│  │ Celkový počet nálezů:                              │     │
│  │ 🔴 Kritická ➟ [2]                                  │     │
│  │ 🟠 Vysoká ➟ [1]                                    │     │
│  │                                                     │     │
│  │ Tabulka nálezů...                                  │     │
│  └────────────────────────────────────────────────────┘     │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│              app_gradio.py zobrazí report                   │
└─────────────────────────────────────────────────────────────┘
```

---

## 🎯 Kde se používají steering files

### 1. **workflow-postup.md**
- **Kdy:** Krok 3 (LLM Review)
- **Jak:** Součást system promptu
- **Účel:** Definuje krok-za-krokem postup analýzy

### 2. **behaviour-persona.md**
- **Kdy:** Krok 3 (LLM Review)
- **Jak:** Součást system promptu
- **Účel:** Definuje styl komunikace a zakázané fráze

### 3. **vulnerabilities-db.md**
- **Kdy:** Krok 3 (LLM Review)
- **Jak:** Součást system promptu
- **Účel:** Znalostní báze pro identifikaci slabin

### 4. **output-format.md**
- **Kdy:** 
  - Krok 3 (LLM definuje strukturu nálezů)
  - Krok 4 (generate_report_node formátuje finální report)
- **Jak:** 
  - Součást system promptu
  - Přímá implementace v `generate_report_node()`
- **Účel:** Přesná šablona výstupního reportu

---

## 🔍 Detail: Krok 3 - LLM Review

```
┌──────────────────────────────────────────────────────────────┐
│               agent/tools/llm_review.py                      │
│                create_analysis_prompt()                      │
└────────────────────────┬─────────────────────────────────────┘
                         │
                         ▼
         ┌───────────────────────────────────┐
         │   steering_loader.py              │
         │   build_system_prompt()           │
         └───────────────┬───────────────────┘
                         │
                         │ NAČTE A SLOŽÍ:
                         │
         ┌───────────────┴───────────────────────┐
         │                                       │
         ▼                                       ▼
┌─────────────────────┐              ┌─────────────────────┐
│ behaviour-persona   │              │ workflow-postup     │
│                     │              │                     │
│ • Tón komunikace    │              │ Krok 1: Identifikuj│
│ • Zakázané fráze    │              │ Krok 2: Mapuj      │
│ • Pravidla jistoty  │              │ Krok 3: Kontroluj  │
└─────────────────────┘              └─────────────────────┘
         │                                       │
         └───────────────┬───────────────────────┘
                         │
                         ▼
         ┌───────────────────────────────────┐
         │                                   │
         ▼                                   ▼
┌─────────────────────┐         ┌─────────────────────┐
│ vulnerabilities-db  │         │ output-format       │
│                     │         │                     │
│ Python slabing:     │         │ Formát nálezů:      │
│ • SQL Injection     │         │ - SEVERITY:         │
│ • Command Injection │         │ - TYPE:             │
│ • Broken Auth       │         │ - LINE:             │
│ ...                 │         │ - DESCRIPTION:      │
└─────────────────────┘         └─────────────────────┘
         │                                   │
         └───────────────┬───────────────────┘
                         │
                         ▼
         ┌───────────────────────────────────┐
         │   KOMPLETNÍ SYSTEM PROMPT         │
         │                                   │
         │ # ROLE A CHOVÁNÍ                  │
         │ [obsah behaviour-persona.md]      │
         │                                   │
         │ # POSTUP ANALÝZY                  │
         │ [obsah workflow-postup.md]        │
         │                                   │
         │ # ZNALOSTNÍ BÁZE                  │
         │ [obsah vulnerabilities-db.md]     │
         │                                   │
         │ # FORMÁT VÝSTUPU                  │
         │ [obsah output-format.md]          │
         └───────────────┬───────────────────┘
                         │
                         │ + analyzovaný kód
                         │ + SAST nálezy
                         │
                         ▼
                    ┌─────────┐
                    │   LLM   │
                    └─────────┘
```

---

## 📝 Detail: Krok 4 - Generate Report

```
┌──────────────────────────────────────────────────────────────┐
│              agent/graph.py: generate_report_node()          │
└────────────────────────┬─────────────────────────────────────┘
                         │
                         ▼
         ┌───────────────────────────────────┐
         │ Vstup:                            │
         │ • all_findings (seznam nálezů)    │
         │ • file_name                       │
         │ • language                        │
         └───────────────┬───────────────────┘
                         │
                         ▼
         ┌───────────────────────────────────┐
         │ Krok 1: Počítání podle závažnosti │
         │  critical: X                      │
         │  high: Y                          │
         │  medium: Z                        │
         └───────────────┬───────────────────┘
                         │
                         ▼
         ┌───────────────────────────────────┐
         │ Krok 2: Rozhodnutí o formátu      │
         │  IF findings == []:               │
         │     použij "souhrn bez problému"  │ ← output-format.md
         │  ELSE:                            │
         │     použij "souhrn s problémy"    │ ← output-format.md
         └───────────────┬───────────────────┘
                         │
                         ▼
         ┌───────────────────────────────────┐
         │ Krok 3: Sestavení souhrnu         │
         │  **soubor** [jazyk]               │
         │                                   │
         │  Celkový počet nálezů:            │
         │  🔴 Kritická ➟ [X]                │
         │  🟠 Vysoká ➟ [Y]                  │
         │  ...                              │
         └───────────────┬───────────────────┘
                         │
                         ▼
         ┌───────────────────────────────────┐
         │ Krok 4: Celkové hodnocení rizika  │
         │  IF critical > 0:                 │
         │    "🔴 KRITICKÉ"                  │
         │  ELIF high > 0:                   │
         │    "🟠 VYSOKÉ"                    │
         │  ...                              │
         └───────────────┬───────────────────┘
                         │
                         ▼
         ┌───────────────────────────────────┐
         │ Krok 5: Tabulka nálezů            │
         │  | ID | Závažnost | Typ | ... |   │ ← přesný formát
         │  |----|-----------|-----|-----|   │   z output-format.md
         │  | 1  | 🔴 Crit  | SQL | ... |   │
         └───────────────┬───────────────────┘
                         │
                         ▼
         ┌───────────────────────────────────┐
         │ Krok 6: Výzva k vysvětlení        │
         │  "Chceš vysvětlit... [ID]?"       │ ← output-format.md
         └───────────────┬───────────────────┘
                         │
                         ▼
         ┌───────────────────────────────────┐
         │       state["report"] = ...       │
         └───────────────────────────────────┘
```

---

## 🔄 Jak změna steering file ovlivní výstup

### Příklad: Změna `output-format.md`

**Před:**
```markdown
| 📌 ID | 📊 Závažnost | ⚠️ Typ nebezpečí | ...
```

**Po změně:**
```markdown
| 🆔 ID | 🚨 Riziko | 🐛 Chyba | ...
```

**Výsledek:**
```python
# V generate_report_node():
report += "| 🆔 ID | 🚨 Riziko | 🐛 Chyba | ...\n"
                ↑         ↑         ↑
        automaticky použije nový formát
```

---

## 🎯 Shrnutí

1. **Steering files** = Single source of truth pro chování agenta
2. **Načítání** = Automatické při každé analýze
3. **Použití** = 
   - System prompt pro LLM (Krok 3)
   - Formátování reportu (Krok 4)
4. **Změna** = Editace .md souboru → okamžitý efekt

**Žádná editace Python kódu není potřeba pro změnu chování!**
