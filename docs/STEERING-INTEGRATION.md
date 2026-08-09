# Integrace Steering Files do Agenta

## Provedené změny

### 1. Vytvořen modul `codefender/agent/steering_loader.py`

Tento modul načítá všechny steering files z `codefender/steering/` a sestavuje z nich kompletní system prompt pro agenta.

**Funkce:**
- `load_steering_files()` - načte všechny .md soubory ze steering složky
- `build_system_prompt()` - sestaví kompletní system prompt v logickém pořadí
- `get_steering_content(name)` - vrátí obsah konkrétního steering file

**Pořadí načítání steering files:**
1. `behaviour-persona.md` - definuje roli a chování agenta
2. `workflow-postup.md` - definuje přesný postup analýzy
3. `vulnerabilities-db.md` - znalostní báze bezpečnostních slabin
4. `output-format.md` - požadovaný formát výstupu

### 2. Upraven `codefender/agent/tools/llm_review.py`

- Import `steering_loader` modulu
- Funkce `create_analysis_prompt()` nyní používá `build_system_prompt()`
- LLM dostává kompletní instrukce ze všech steering files
- Agent se řídí workflow z `workflow-postup.md`
- Agent používá znalostní bázi z `vulnerabilities-db.md`

### 3. Upraven `codefender/agent/graph.py`

- Funkce `generate_report_node()` nyní formátuje výstup přesně podle `output-format.md`
- Report obsahuje:
  - Souhrn s počty nálezů podle závažnosti
  - Celkové hodnocení rizika
  - Tabulku nálezů ve formátu ze steering file
  - Výzvu k vysvětlení konkrétního nálezu

## Jak to funguje

### Při spuštění analýzy:

1. **Načtení steering files** - `steering_loader.py` načte všechny instrukce
2. **Sestavení system promptu** - z jednotlivých files se složí kompletní prompt
3. **Analýza kódu** - LLM dostává:
   - System prompt se všemi pravidly
   - Analyzovaný kód
   - Nálezy ze statických nástrojů
4. **Generování reportu** - výstup se formátuje podle `output-format.md`

### Výhody:

✅ **Konzistence** - Agent se vždy řídí stejnými pravidly  
✅ **Údržba** - Změna pravidel = editace steering file  
✅ **Transparentnost** - Veškeré instrukce jsou v `codefender/steering/`  
✅ **Testovatelnost** - Lze snadno porovnat výstup s požadovaným formátem  

## Testování

### Test 1: Ověření načítání steering files

```bash
python codefender/agent/steering_loader.py
```

**Očekávaný výstup:**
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
python run.py
```

Nahrát soubor z `codefender/test_cases/vulnerable/` a ověřit:
- ✅ Report odpovídá formátu z `output-format.md`
- ✅ Závažnosti jsou správně označeny emoji
- ✅ Tabulka obsahuje všechny sloupce
- ✅ Agent se ptá na vysvětlení konkrétního ID

### Test 3: Kontrola chování agenta

Podle `behaviour-persona.md` by měl agent:
- ❌ Nepoužívat AI fráze jako "Skvělá otázka!"
- ✅ Mluvit technicky a odborně
- ✅ Pokud si není jistý, explicitně to uvést
- ❌ Nevymýšlet problémy, které v kódu nejsou

## Struktura steering files

```
codefender/steering/
├── behaviour-persona.md    # Jak má agent komunikovat
├── output-format.md         # Přesný formát výstupu (šablona)
├── product.md               # Účel a cíl projektu
├── structure.md             # Struktura repozitáře
├── tech.md                  # Technologický stack
├── vulnerabilities-db.md    # Katalog bezpečnostních slabin
└── workflow-postup.md       # Postup analýzy (krok za krokem)
```

## Přidání nového steering file

1. Vytvoř nový `.md` soubor v `codefender/steering/`
2. (Volitelné) Přidej YAML frontmatter:
   ```yaml
   ---
   inclusion: always
   ---
   ```
3. Soubor se automaticky načte při příštím spuštění
4. Pro specifické použití upravit `codefender/agent/steering_loader.py` funkci `build_system_prompt()`

## Troubleshooting

### Problém: Steering files se nenačítají

**Řešení:**
- Zkontroluj cestu: `codefender/steering/*.md` musí existovat
- Ověř oprávnění ke čtení souborů
- Spusť `python codefender/agent/steering_loader.py` pro test

### Problém: Agent ignoruje pravidla ze steering files

**Řešení:**
- Zkontroluj, že `codefender/agent/tools/llm_review.py` importuje `steering_loader`
- Ověř, že `create_analysis_prompt()` volá `build_system_prompt()`
- Zkontroluj délku system promptu (nesmí být prázdný)

### Problém: Report neodpovídá formátu

**Řešení:**
- Zkontroluj `generate_report_node()` v `codefender/agent/graph.py`
- Porovnej výstup s šablonou v `codefender/steering/output-format.md`
- Ověř, že emoji symboly jsou správně zakódované (UTF-8)

## Další kroky

### Rozšíření funkcionality:

1. **Dynamické načítání podle jazyka**
   - Načítat pouze relevantní část `vulnerabilities-db.md` podle detekovaného jazyka

2. **Cachování steering files**
   - Načíst při startu aplikace místo při každé analýze

3. **Validace steering files**
   - Ověřit strukturu a kompletnost při načítání

4. **Hot reload**
   - Automaticky znovu načíst steering files při změně
