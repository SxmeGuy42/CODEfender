# Reorganizace projektu - Oddělení konfigurace

## Datum: 2026-08-09

---

## 🎯 Cíl reorganizace

Jasně oddělit konfiguraci CODEfender agenta od Kiro IDE konfigurace.

---

## 📋 Před reorganizací

```
CODEfender/
└── .kiro/
    ├── steering/         ← Pro CODEfender agenta
    │   ├── product.md
    │   ├── tech.md
    │   └── ...
    └── specs/            ← Dokumentace projektu
        └── security-web-agent/
```

**Problém:**
- `.kiro/` složka je určena pro Kiro IDE
- Steering files pro CODEfender byly mezi Kiro konfigurací
- Specs byly technicky dokumentace, ne IDE konfigurace
- Nepřehledné prolínání

---

## 📋 Po reorganizaci

```
CODEfender/
├── config/
│   └── steering/         ← Pro CODEfender agenta
│       ├── product.md
│       ├── tech.md
│       ├── structure.md
│       ├── behaviour-persona.md
│       ├── workflow-postup.md
│       ├── vulnerabilities-db.md
│       └── output-format.md
├── docs/
│   └── specs/            ← Dokumentace pro vývojáře
│       └── security-web-agent/
│           ├── requirements.md
│           ├── design.md
│           └── tasks.md
└── .kiro/                ← Pouze pro Kiro IDE
    ├── hooks/
    ├── agents/
    └── settings/
```

**Výhody:**
- ✅ Jasné oddělení odpovědností
- ✅ `config/` = runtime konfigurace CODEfender agenta
- ✅ `docs/` = dokumentace pro lidi
- ✅ `.kiro/` = konfigurace Kiro IDE

---

## 🔧 Technické změny

### 1. Přesun steering files

**Původní:** `.kiro/steering/*.md`  
**Nové:** `config/steering/*.md`

### 2. Aktualizace `agent/steering_loader.py`

```python
# PŘED:
steering_dir = Path(__file__).parent.parent / ".kiro" / "steering"

# PO:
steering_dir = Path(__file__).parent.parent / "config" / "steering"
```

### 3. Přesun specs

**Původní:** `.kiro/specs/security-web-agent/*.md`  
**Nové:** `docs/specs/security-web-agent/*.md`

### 4. Aktualizace všech odkazů

- ✅ README.md
- ✅ config/steering/structure.md
- ✅ Všechny dokumentační soubory

---

## 📝 Co to znamená pro uživatele

### Pro vývojáře CODEfender:

**Chci změnit chování agenta:**
- Edituj soubory v `config/steering/`
- Změna se projeví při příštím spuštění analýzy

**Chci aktualizovat dokumentaci:**
- Edituj soubory v `docs/`
- Specs jsou v `docs/specs/security-web-agent/`

**Chci přidat Kiro IDE hook:**
- Vytvoř hook v `.kiro/hooks/`
- Toto NEOVLIVNÍ CODEfender agenta

### Pro Kiro IDE:

**Kiro IDE nyní:**
- Ignoruje `config/` složku (není to jeho konfigurace)
- Ignoruje `docs/specs/` (je to dokumentace)
- Používá pouze `.kiro/` pro své účely

---

## 🧪 Ověření změn

### Test 1: Steering files se načítají správně

```bash
python agent/steering_loader.py
```

Očekávaný výstup:
```
🔍 Načítám steering files...
✅ Načteno 7 souborů:
   - behaviour-persona.md
   - output-format.md
   - product.md
   - structure.md
   - tech.md
   - vulnerabilities-db.md
   - workflow-postup.md

📝 System prompt má délku: XXXXX znaků
```

### Test 2: Analýza funguje

```bash
python app_gradio.py
```

- Nahrát testovací soubor
- Ověřit, že report odpovídá formátu z `config/steering/output-format.md`
- Ověřit, že agent používá pravidla z `config/steering/behaviour-persona.md`

### Test 3: Dokumentace je aktuální

- Otevřít README.md
- Všechny odkazy na steering files vedou do `config/steering/`
- Všechny odkazy na specs vedou do `docs/specs/`

---

## 📚 Aktualizované soubory

### Kód:
- ✅ `agent/steering_loader.py` - cesta k steering files

### Konfigurace:
- ✅ `config/steering/structure.md` - nová struktura projektu

### Dokumentace:
- ✅ `README.md` - odkazy na steering files a specs
- ✅ `docs/KIRO-FILES-UPDATE.md` - historie změn
- ✅ `docs/PROJECT-REORGANIZATION.md` - tento soubor

---

## 🔄 Migrace z původní struktury

Pokud máš lokální změny v `.kiro/steering/`:

1. **Zálohuj si změny:**
   ```bash
   Copy-Item -Path ".kiro\steering\*" -Destination "backup\" -Recurse
   ```

2. **Přenesi změny do nové struktury:**
   ```bash
   Copy-Item -Path "backup\*.md" -Destination "config\steering\" -Force
   ```

3. **Ověř, že agent načítá nové soubory:**
   ```bash
   python agent/steering_loader.py
   ```

---

## 🎓 Důvody této struktury

### Separace podle účelu:

**`config/`**
- Runtime konfigurace
- Načítá se programově
- Ovlivňuje chování aplikace

**`docs/`**
- Dokumentace pro lidi
- Čte se manuálně
- Neovlivňuje runtime

**`.kiro/`**
- IDE specifická konfigurace
- Pro tooling (Kiro IDE)
- Neovlivňuje CODEfender agenta

### Standardní praxe:

Tato struktura odpovídá běžným konvencím:
- `config/` - Django, Rails, Spring Boot
- `docs/` - většina open-source projektů
- `.ide-name/` - IDE specifické soubory (`.vscode/`, `.idea/`)

---

## 📌 Důležité poznámky

1. **`.kiro/` složka zůstává**
   - Pro Kiro IDE hooks, agents, settings
   - Nepřejmenováváme ji
   - Je prázdná pokud nepoužíváš Kiro IDE features

2. **Steering files frontmatter**
   - `---\ninclusion: always\n---` v souborech
   - Toto bylo pro Kiro IDE steering
   - Ponecháváme pro kompatibilitu, ale CODEfender agent to ignoruje

3. **Specs nejsou runtime**
   - `docs/specs/` jsou čistě dokumentační
   - Nejsou načítány do system promptu
   - Slouží pro vývojáře projektu

---

**Verze:** 2.2 (Reorganizace projektu)  
**Předchozí verze:** 2.1 (Integrace Steering Files + Aktualizace na Gradio)
