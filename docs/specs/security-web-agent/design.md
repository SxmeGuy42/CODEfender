# Design Document – Security Web Agent

## Overview

Technický návrh webové aplikace odpovídající požadavkům v `requirements.md`.
Chování agenta (pravidla, znalostní báze, formát výstupu) je řízeno soubory
v `.kiro/steering/` – tento dokument je pouze o tom, JAK jsou tato pravidla
technicky propojena s aplikací, nepřepisuje jejich obsah.

Aplikace kombinuje Gradio UI pro uživatelské rozhraní s LangGraph agentem pro orchestraci analýzy. Agent integruje statické analytické nástroje (SAST) s LLM interpretací, aby poskytl komplexní bezpečnostní analýzu kódu v pěti podporovaných jazycích (Python, PHP, JavaScript/TypeScript, C++, SQL).

## Architecture

### Architectural Diagram

```
┌─────────────────┐        upload file          ┌──────────────────────┐
│   Gradio UI    │ ───────────────────▶ │  LangGraph Agent    │
│ (app_gradio.py)│ ◀─────────────────── │  (agent/graph.py)   │
└─────────────────┘        return report        └──────────┬───────────┘
                                                          │
                                   ┌──────────────────────┼──────────────────────┐
                                   ▼                      ▼                      ▼
                         ┌──────────────────┐   ┌──────────────────┐   ┌──────────────────┐
                         │static_analysis.py│   │  llm_review.py   │   │steering_loader.py│
                         │(Bandit, Semgrep, │   │ (volání LLM API  │   │  (načte steering │
                         │ ESLint, Cppcheck)│   │Claude/GPT)       │   │  files do promptu)│
                         └──────────────────┘   └──────────────────┘   └──────────────────┘
```

### Key Architectural Decisions

1. **Separation of Concerns**: Steering files v `.kiro/steering/` definují chování agenta (pravidla, znalostní báze, formát výstupu), zatímco aplikační kód implementuje technickou orchestraci.

2. **LangGraph State Machine**: Agent používá stavový graf se čtyřmi uzly (`identify_context` → `static_analysis` → `llm_review` → `generate_report`) pro deterministické zpracování.

3. **Hybrid Analysis**: Kombinace statických analytických nástrojů s LLM interpretací pro vyvážení přesnosti a pokrytí.

4. **Gradio Tabs UI**: Záložkové rozhraní pro oddělení analýzy, vysvětlení nálezů a informací o aplikaci.

### Data Flow

1. Uživatel nahraje soubor → Gradio uloží obsah a předá agentovi
2. `identify_context` uzel identifikuje jazyk (podle přípony a obsahu)
3. `static_analysis` uzel spustí odpovídající SAST nástroje z `tech.md`
4. `llm_review` uzel spojí výstup nástrojů s LLM analýzou podle steering files
5. `generate_report` uzel naformátuje finální report podle `output-format.md`
6. Gradio zobrazí report uživateli
7. Uživatel může zadat ID nálezu v druhé záložce pro detailní vysvětlení
8. Na explicitní žádost (potvrzení) agent vygeneruje opravený kód

## Components and Interfaces

### 1. Gradio UI Component (`app_gradio.py`)

**Responsibilities:**
* Zajišťuje záložkové rozhraní s File upload komponentou, zobrazením výsledků a možností vysvětlení nálezů
* Při spuštění zobrazí uvítací zprávu podle pravidel v `behaviour-persona.md`
* Předává obsah nahraného souboru do LangGraph agenta a zobrazuje report
* Umožňuje vysvětlení konkrétního nálezu podle ID

**Interfaces:**
* Input: Soubor od uživatele, ID nálezu pro vysvětlení
* Output: Strukturovaný report, detailní vysvětlení nálezu, chybové zprávy

### 2. LangGraph Agent Component (`agent/graph.py`, `agent/state.py`, `agent/steering_loader.py`)

**Responsibilities:**
* Stavový graf se čtyřmi hlavními uzly: `identify_context` → `static_analysis` → `llm_review` → `generate_report`
* `steering_loader.py` načítá obsah všech steering files a sestavuje system prompt pro LLM
* Stav (`state.py`) uchovává: nahraný kód, jazyk, výsledky SAST nástrojů, seznam nálezů
* `generate_report` node formátuje výstup přesně podle `output-format.md`

**Interfaces:**
* Input: Kód k analýze, název souboru
* Output: Strukturovaný report nálezů, seznam nálezů pro detailní vysvětlení

**State Schema:**
* `file_content`: String – nahraný zdrojový kód
* `file_name`: String – název souboru
* `language`: String – detekovaný programovací jazyk
* `static_analysis_findings`: List – nálezy ze SAST nástrojů
* `llm_review_findings`: List – nálezy z LLM analýzy
* `all_findings`: List – konsolidovaný seznam všech nálezů
* `report`: String – finální formátovaný report

### 3. Tools Component (`agent/tools/`)

**3.1 Static Analysis Tool (`static_analysis.py`)**

**Responsibilities:**
* Wrapper funkce pro spuštění Bandit/Semgrep/ESLint/Cppcheck/Flawfinder podle detekovaného jazyka
* Vrací strukturovaný JSON s nálezy

**Interfaces:**
* Input: Kód, detekovaný jazyk
* Output: JSON obsahující nálezy jednotlivých nástrojů

**3.2 LLM Review Tool (`llm_review.py`)**

**Responsibilities:**
* Načte system prompt ze steering files pomocí `steering_loader.py`
* Sestaví finální prompt (steering kontext + výsledky statické analýzy + kód)
* Zavolá vybraný LLM model (Claude nebo GPT)

**Interfaces:**
* Input: Kód, výsledky SAST, detekovaný jazyk
* Output: LLM response s nalezenými zranitelnostmi ve strukturovaném formátu

### 4. Configuration Component

**Model Configuration (`agent/graph.py`)**
* Konstanty `ANTHROPIC_API_KEY` a `OPENAI_API_KEY` definují API klíče přímo v kódu
* Funkce `create_llm()` vybírá model podle toho, který klíč je vyplněn
* Pro změnu modelu je potřeba editovat `graph.py`

**UI Configuration (Gradio Themes)**
* Použití výchozího Gradio tématu s možností customizace přes `theme` parameter
* Port 8080 definovaný v `demo.launch(server_port=8080)`

## Data Models

### Agent State Model

```typescript
interface AgentState {
  code: string;              // Nahraný zdrojový kód
  language: string;          // Detekovaný jazyk (python|php|javascript|typescript|cpp|c|sql)
  static_results: {          // Výsledky statických nástrojů
    [toolName: string]: {
      findings: Finding[];
      status: "success" | "failed" | "skipped";
    }
  };
  findings: Finding[];       // Konsolidovaný seznam nálezů
  conversation_history: Message[]; // Historie pro doptávání
  selected_model: string;    // Vybraný LLM model
}
```

### Security Finding Model

```typescript
interface Finding {
  id: string;                // Unikátní identifikátor nálezu
  severity: "critical" | "high" | "medium" | "low" | "info";
  category: string;          // Kategorie podle vulnerabilities-db.md
  title: string;             // Stručný popis problému
  description: string;       // Detailní popis
  location: {
    file: string;
    line: number;
    code_snippet: string;
  };
  confidence: "high" | "medium" | "low"; // Jistota detekce
  source: "static" | "llm" | "hybrid"; // Zdroj detekce
  cwe_id?: string;           // CWE identifikátor, pokud dostupný
  recommendation: string;    // Doporučená oprava
}
```

### SAST Tool Result Model

```typescript
interface SASTResult {
  tool_name: string;         // Název nástroje (bandit, semgrep, eslint, etc.)
  status: "success" | "failed" | "skipped";
  execution_time_ms: number;
  findings: {
    rule_id: string;
    severity: string;
    message: string;
    line: number;
    column?: number;
  }[];
  error?: string;            // Chybová zpráva pokud status !== "success"
}
```

### Supported Languages Model

```typescript
type SupportedLanguage = "python" | "php" | "javascript" | "typescript" | "cpp" | "c" | "sql";

interface LanguageConfig {
  extensions: string[];      // Podporované přípony
  static_tools: string[];    // Nástroje pro tento jazyk
  detection_patterns: RegExp[]; // Regex vzory pro detekci
}
```

## Correctness Properties

### P1: Language Detection Correctness
**Property:** Pro každý nahraný soubor MUSÍ být správně detekován programovací jazyk na základě přípony a obsahu.

**Formální specifikace:**
```
∀ file : UploadedFile,
  IF file.extension ∈ SupportedExtensions THEN
    detected_language = detect_language(file) ∧
    detected_language ∈ SupportedLanguages
```

**Verification:** Unit testy s referenčními soubory pro každý podporovaný jazyk.

### P2: SAST Tool Execution Completeness
**Property:** Pro detekovaný jazyk MUSÍ být spuštěny všechny nástroje definované v `tech.md`, nebo musí být zaznamenáno jejich selhání.

**Formální specifikace:**
```
∀ language : SupportedLanguage,
  tools = get_tools_for_language(language) ∧
  ∀ tool ∈ tools,
    result[tool].status ∈ {success, failed, skipped} ∧
    (result[tool].status = failed → result[tool].error ≠ null)
```

**Verification:** Integration testy ověřující spuštění všech nástrojů + error handling.

### P3: Report Format Consistency
**Property:** Vygenerovaný report MUSÍ odpovídat formátu definovanému v `output-format.md` pro všechny tři případy (A: nálezy, B: čistý kód, C: opravený kód).

**Formální specifikace:**
```
∀ analysis_result : AnalysisResult,
  report = generate_report(analysis_result) ∧
  CASE analysis_result OF
    has_findings → validates_against(report, format_A)
    no_findings  → validates_against(report, format_B)
    fix_requested → validates_against(report, format_C)
```

**Verification:** Schema validation proti šablonám z `output-format.md`.

### P4: Preservation of Non-Buggy Code
**Property:** Při generování opraveného kódu MUSÍ být zachovány všechny části kódu, které nejsou součástí identifikovaných zranitelností.

**Formální specifikace:**
```
∀ code : SourceCode, fixed_code = generate_fix(code),
  ∀ line ∈ code WHERE ¬is_vulnerable(line),
    line ∈ fixed_code ∨ semantically_equivalent(line, fixed_code)
```

**Verification:** Diff analysis mezi původním a opraveným kódem s ručním review.

### P5: Steering Context Injection
**Property:** Do každého LLM promptu MUSÍ být načteny všechny relevantní steering soubory jako systémový kontext.

**Formální specifikace:**
```
∀ llm_call : LLMInvocation,
  required_files = {product.md, tech.md, workflow-postup.md, 
                    vulnerabilities-db.md, behaviour-persona.md, output-format.md} ∧
  ∀ file ∈ required_files,
    content(file) ⊆ llm_call.system_prompt
```

**Verification:** Unit testy ověřující přítomnost všech steering souborů v promptu.

## Error Handling

### SAST Tool Failures

**Scenario:** SAST nástroj selže (chybí binárka, timeout, incompatible version)

**Handling:**
* Agent pokračuje pouze s LLM analýzou
* V reportu uvede, že daný nástroj nebyl spuštěn
* Logování detailů selhání do `logs/app.log`
* Status nástroje nastaven na `"failed"` s chybovou zprávou

**User Impact:** Snížená přesnost detekce, ale analýza pokračuje

### Unsupported File Types

**Scenario:** Nahraný soubor je v nepodporovaném jazyce nebo má neplatnou příponu

**Handling:**
* UI vrátí uživateli jasnou chybovou zprávu: "Nepodporovaný typ souboru. Podporované jazyky: Python, PHP, JavaScript/TypeScript, C++, SQL"
* Analýza se nespustí
* Žádné logování (validní uživatelský vstup)

**User Impact:** Okamžitá zpětná vazba, možnost nahrát jiný soubor

### File Size Limits

**Scenario:** Nahraný soubor překračuje maximální velikost (např. >10MB)

**Handling:**
* UI zobrazí chybovou zprávu před odesláním: "Soubor je příliš velký. Maximální velikost: 10 MB"
* Soubor není odeslán na server
* Front-end validace

**User Impact:** Preventivní ochrana proti přetížení systému

### LLM API Failures

**Scenario:** LLM API vrátí chybu (rate limit, timeout, invalid API key)

**Handling:**
* Zachycení specifické chyby (rate limit vs. auth vs. timeout)
* Uživatelské zprávy:
  * Rate limit: "LLM API dosáhlo limitu. Zkuste to prosím za chvíli."
  * Auth: "Chyba autentizace LLM API. Zkontrolujte konfiguraci."
  * Timeout: "LLM API timeout. Zkuste to prosím znovu."
* Logování stacktrace do `logs/app.log`
* Možnost retry (uživatel může zkusit znovu)

**User Impact:** Jasná zpětná vazba s možností opakování

### Malformed Code

**Scenario:** Nahraný kód je syntakticky neplatný

**Handling:**
* Statické nástroje mohou selhat → zpracováno jako SAST Tool Failure
* LLM analýza pokračuje (může identifikovat syntaktické chyby jako součást reportu)
* Agent nevrací chybu, ale v reportu může zmínit syntaktické problémy

**User Impact:** Analýza pokračuje, syntaktické chyby mohou být součástí reportu

### Unexpected Exceptions

**Scenario:** Neočekávaná výjimka (null pointer, unhandled exception)

**Handling:**
* Global exception handler v Chainlit
* Logování full stacktrace do `logs/app.log`
* Uživateli zobrazena obecná chybová zpráva: "Došlo k neočekávané chybě. Zkuste to prosím znovu."
* Žádné citlivé informace (stack trace) nejsou zobrazeny uživateli

**User Impact:** Graceful degradation, možnost retry

### Security Concerns

**Handling:**
* Nahraný kód se **nikdy nespouští** (pouze statická analýza)
* `.env` soubor nesmí být commitován (ochrana API klíčů)
* Dočasné soubory se mažou po dokončení analýzy
* Žádné logování uživatelského kódu (pouze metadata)

## Testing Strategy

### Unit Testing

**Scope:** Jednotlivé funkce a metody v izolaci

**Test Categories:**

1. **Language Detection**
   * Testovat detekci pro všechny podporované jazyky
   * Edge cases: soubory bez přípony, smíšený obsah
   * Test data: `test_cases/detection/`

2. **SAST Tool Wrappers**
   * Mock výstupy jednotlivých nástrojů
   * Testovat parsing výstupů do jednotného formátu
   * Error handling (missing binary, timeout)

3. **Report Formatting**
   * Validace proti schématu z `output-format.md`
   * Tři případy: nálezy (A), čistý kód (B), oprava (C)
   * Edge cases: prázdný seznam nálezů, velmi dlouhý kód

4. **State Management**
   * Testovat přechody mezi uzly LangGraph
   * Validace stavu po každém kroku
   * Persistence conversation history

**Tools:** pytest, unittest.mock

**Coverage Target:** >90% pro kritické komponenty (agent logic, tools)

### Integration Testing

**Scope:** Interakce mezi komponentami

**Test Categories:**

1. **End-to-End Analysis Flow**
   * Upload souboru → detekce jazyka → SAST → LLM → report
   * Testovat s reálnými soubory z `test_cases/vulnerable/` a `test_cases/clean/`
   * Ověřit kompletnost reportu

2. **LLM Integration**
   * Mock LLM API responses
   * Testovat sestavení promptu (včetně steering context)
   * Ověřit handling různých typů odpovědí

3. **Chainlit UI Integration**
   * Testovat upload flow
   * Streaming responses
   * Model selection dropdown

**Tools:** pytest-integration, LangChain test utilities

### Accuracy Testing

**Objective:** Ověřit přesnost detekce bezpečnostních zranitelností

**Methodology:**

1. **Test Dataset**
   * `test_cases/vulnerable/`: Soubory s known vulnerabilities pro každý jazyk
   * `test_cases/clean/`: Bezpečné soubory bez zranitelností
   * Minimálně 10 souborů na jazyk a kategorii

2. **Metrics**
   * **True Positives (TP)**: Správně detekované zranitelnosti
   * **False Positives (FP)**: Falešné poplachy
   * **True Negatives (TN)**: Správně označené čisté soubory
   * **False Negatives (FN)**: Nedetekované zranitelnosti
   
   * **Precision**: TP / (TP + FP)
   * **Recall**: TP / (TP + FN)
   * **F1 Score**: 2 × (Precision × Recall) / (Precision + Recall)

3. **Target Thresholds**
   * Precision: >85% (max. 15% false positives)
   * Recall: >80% (max. 20% false negatives)
   * F1 Score: >82%

4. **Results Tracking**
   * Uložení výsledků do `results/evaluation.csv`
   * Breakdown podle jazyka a severity
   * Longitudinální tracking pro fáze 5–6 projektu

**Tools:** Custom evaluation script, pandas pro analýzu

### Performance Testing

**Scope:** Rychlost analýzy a resource usage

**Test Categories:**

1. **Analysis Speed**
   * Měřit čas od uploadu po zobrazení reportu
   * Target: <30s pro soubory <1000 řádků
   * Breakdown: detection (1s), SAST (10-15s), LLM (10-15s), formatting (1s)

2. **Concurrent Sessions**
   * Testovat 5 paralelních analýz
   * Ověřit stabilitu a izolaci session state

3. **Memory Usage**
   * Monitor memory footprint během analýzy
   * Target: <2GB RAM per session

**Tools:** pytest-benchmark, memory_profiler

### Security Testing

**Scope:** Bezpečnost samotné aplikace

**Test Categories:**

1. **Code Execution Prevention**
   * Ověřit, že nahraný kód se nikdy nespouští
   * Testovat injection attempts (malicious code)

2. **Secrets Protection**
   * Ověřit, že `.env` není commitován
   * Testovat handling API keys

3. **Temporary File Cleanup**
   * Ověřit, že dočasné soubory se mažou po analýze
   * Testovat failure scenarios (cleanup i při chybě)

**Tools:** Custom security audit script

### Manual Testing Checklist

- [ ] UI responsiveness (různé velikosti obrazovky)
- [ ] Tmavý režim správně aplikován
- [ ] Model selection dropdown funkční
- [ ] Streaming zobrazuje postupně
- [ ] Chybové zprávy jsou user-friendly
- [ ] Doptávání funguje korektně (max. 1 otázka najednou)
- [ ] Generování opraveného kódu pouze na vyžádání

---

**Note:** Tato testovací strategie podporuje iterativní vývoj v rámci šestitýdenního projektu. Priority testování odpovídají fázím projektu (viz requirements.md).



