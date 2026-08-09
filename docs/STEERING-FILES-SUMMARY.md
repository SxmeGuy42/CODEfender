# Shrnutí: Integrace Steering Files

## Co bylo provedeno

Projekt CODEfender byl upraven tak, aby se agent automaticky řídil pravidly a instrukcemi ze steering files v `.kiro/steering/`.

---

## 🎯 Účel

**Před úpravou:**
- Agent měl instrukce přímo zakódované v kódu
- Změna chování = editace Python souborů
- Nepřehledné, náchylné k chybám

**Po úpravě:**
- Agent načítá instrukce ze steering files
- Změna chování = editace .md souborů v `.kiro/steering/`
- Přehledné, snadno udržovatelné, transparentní

---

## 📂 Které steering files agent používá

| Soubor | Co obsahuje | Jak agent používá |
|--------|-------------|-------------------|
| **behaviour-persona.md** | Styl komunikace, tón, zakázané fráze | Definuje, jak agent mluví s uživatelem |
| **workflow-postup.md** | Krok-za-krokem postup analýzy | Agent postupuje přesně podle těchto kroků |
| **vulnerabilities-db.md** | Katalog bezpečnostních slabin (CWE) | Agent identifikuje slabiny podle této databáze |
| **output-format.md** | Přesná šablona výstupu | Report je formátován přesně podle této šablony |
| **product.md** | Účel a cíl projektu | Kontext pro agenta |
| **structure.md** | Struktura repozitáře | Organizace souborů |
| **tech.md** | Technologický stack | Dostupné nástroje a knihovny |

---

## 🔧 Technická implementace

### 1. Vytvořen nový modul `agent/steering_loader.py`

**Hlavní funkce:**

```python
load_steering_files()  
# Načte všechny .md ze steering složky

build_system_prompt()  
# Sestaví kompletní system prompt pro LLM

get_steering_content(name)  
# Vrátí obsah konkrétního steering file
```

### 2. Upraven `agent/tools/llm_review.py`

**Změna:**
```python
# PŘED:
prompt = "Analyzuj kód podle pevně zakódovaných pravidel..."

# PO:
from ..steering_loader import build_system_prompt
system_prompt = build_system_prompt()
prompt = f"{system_prompt}\n\n{kód_k_analýze}"
```

### 3. Upraven `agent/graph.py`

**Funkce `generate_report_node()` nyní:**
- Generuje report přesně podle `output-format.md`
- Používá správné emoji symboly
- Formátuje tabulku podle šablony
- Ptá se uživatele na vysvětlení podle šablony

---

## 📊 Jak to funguje v praxi

```
1. Spuštění analýzy
   └→ steering_loader.py načte všechny .md soubory

2. Sestavení system promptu
   └→ build_system_prompt() složí instrukce v logickém pořadí:
       - behaviour-persona.md (jak mluvit)
       - workflow-postup.md (jak postupovat)
       - vulnerabilities-db.md (co hledat)
       - output-format.md (jak formátovat)

3. LLM dostává kompletní prompt
   └→ System prompt + analyzovaný kód + nálezy ze SAST

4. LLM odpovídá podle pravidel
   └→ Řídí se workflow, používá databázi, formátuje podle šablony

5. Vygenerování reportu
   └→ generate_report_node() vytvoří výstup podle output-format.md
```

---

## ✅ Výhody

### Pro údržbu:
- **Snadné změny:** Editace .md souboru místo Pythonu
- **Verze:** Změny v steering files viditelné v Git
- **Testovatelnost:** Lze snadno porovnat výstup s šablonou

### Pro transparentnost:
- **Viditelné pravidla:** Všechny instrukce v `.kiro/steering/`
- **Dokumentované chování:** Každý steering file je čitelný markdown
- **Reprodukovatelnost:** Stejný steering file = stejné chování

### Pro rozšíření:
- **Přidání nového jazyka:** Editace `vulnerabilities-db.md`
- **Změna stylu komunikace:** Editace `behaviour-persona.md`
- **Nový workflow:** Editace `workflow-postup.md`

---

## 🧪 Testování

### Test 1: Ověř načítání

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

### Test 2: Analýza testovacího souboru

```bash
python app_gradio.py
```

Nahrát `test_cases/vulnerable/python/sql_injection_01.py`

**Ověř:**
- ✅ Report má formát z `output-format.md`
- ✅ Tabulka obsahuje sloupce: ID, Závažnost, Typ, Soubor ➟ řádek, Popis, Řešení
- ✅ Agent se ptá: "Chceš vysvětlit typ nebezpečí... [stačí napsat ID]?"
- ✅ Agent nemluví AI frázemi (podle `behaviour-persona.md`)

### Test 3: Kontrola workflow

Agent by měl postupovat podle `workflow-postup.md`:
1. ✅ Identifikuje kontext (jazyk, typ souboru)
2. ✅ Mapuje vstupy a výstupy
3. ✅ Kontroluje kritické kategorie v pořadí
4. ✅ Ověřuje nálezy (míra jistoty)
5. ✅ Generuje report podle šablony

---

## 📝 Jak změnit chování agenta

### Příklad 1: Změna stylu komunikace

**Soubor:** `.kiro/steering/behaviour-persona.md`

```markdown
#### Tón komunikace
- Mluvíš přátelsky a podporujícím tónem  ← ZMĚNA TADY
- Používáš emoji pro zpřehlednění
```

### Příklad 2: Přidání nové zranitelnosti

**Soubor:** `.kiro/steering/vulnerabilities-db.md`

Přidej novou sekci:

```markdown
#### **11. Path Traversal (CWE-22)**

**Popis:** Umožňuje útočníkovi přistupovat k souborům mimo povolenou složku.
**Jak identifikovat:**
- Použití `open()` s nekontrolovanou cestou
- Chybějící validace `../` sekvencí
**Jak vyřešit:**
- Validovat cestu proti whitelistu
- Používat `os.path.abspath()` a kontrolovat prefix
```

### Příklad 3: Změna formátu tabulky

**Soubor:** `.kiro/steering/output-format.md`

Uprav sekci "Tabulka nálezů":

```markdown
| 📌 ID | 📊 Závažnost | ⚠️ Typ | 📁 Soubor | 🔢 Řádek | ✏️ Problém | 🛡️ Řešení |
```

Agent automaticky použije nový formát.

---

## 🔄 Aktualizace

Po změně steering files:

1. **Žádný restart není potřeba** při analýze nového souboru
2. **Změna se projeví okamžitě** u příští analýzy
3. **Commitni změny** do Git pro verzování

---

## 🐛 Troubleshooting

### Problém: Agent ignoruje steering files

**Možné příčiny:**
1. Steering files nejsou v `.kiro/steering/*.md`
2. Chyba při načítání (kontroluj konzoli)
3. `llm_review.py` neimportuje `steering_loader`

**Řešení:**
```bash
# Ověř cestu
ls .kiro/steering/

# Ověř načítání
python agent/steering_loader.py

# Zkontroluj import v llm_review.py
# Musí obsahovat: from ..steering_loader import build_system_prompt
```

### Problém: Report neodpovídá formátu

**Řešení:**
1. Zkontroluj `generate_report_node()` v `graph.py`
2. Porovnej výstup s šablonou v `output-format.md`
3. Ověř encoding souborů (UTF-8)

---

## 📚 Související dokumentace

- [STEERING-INTEGRATION.md](STEERING-INTEGRATION.md) - Technická dokumentace
- [CHANGELOG.md](CHANGELOG.md) - Historie změn
- [README.md](../README.md) - Přehled projektu

---

## 🎓 Závěr

Agent CODEfender se nyní plně řídí steering files, což umožňuje:

✅ Snadnou údržbu pravidel  
✅ Transparentní chování  
✅ Verzování instrukcí  
✅ Rychlé úpravy bez editace kódu  

Steering files jsou **single source of truth** pro chování agenta.
