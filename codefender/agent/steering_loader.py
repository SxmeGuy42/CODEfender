"""
Modul pro načítání steering files z codefender/steering/.
Steering files obsahují instrukce pro chování CODEfender agenta.
"""

import os
from pathlib import Path
from typing import Dict


def load_steering_files() -> Dict[str, str]:
    """
    Načte všechny steering files ze složky codefender/steering/.
    
    Returns:
        Dictionary s názvem souboru jako klíčem a obsahem jako hodnotou.
    """
    # Cesta k steering složce (v codefender/steering/)
    steering_dir = Path(__file__).parent.parent / "steering"
    
    if not steering_dir.exists():
        raise FileNotFoundError(
            f"Složka se steering files neexistuje: {steering_dir}"
        )
    
    steering_files = {}
    
    for file_path in steering_dir.glob("*.md"):
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
                # Odstraň YAML frontmatter pokud existuje
                if content.startswith('---'):
                    parts = content.split('---', 2)
                    if len(parts) >= 3:
                        content = parts[2].strip()
                
                steering_files[file_path.stem] = content
        except Exception as e:
            print(f"⚠️  Chyba při načítání {file_path.name}: {e}")
    
    return steering_files


def build_system_prompt() -> str:
    """
    Sestaví komplexní system prompt z všech steering files.
    
    Returns:
        Kompletní system prompt pro agenta.
    """
    steering = load_steering_files()
    
    # Základní instrukce
    system_prompt = """Jsi CODEfender - bezpečnostní analytik kódu specializující se na detekci zranitelností a bezpečnostních slabin.

Tvým úkolem je analyzovat předložený kód podle přesně definovaného postupu a pravidel.

"""
    
    # Přidání jednotlivých steering files v logickém pořadí
    
    # 1. Role a chování
    if 'behaviour-persona' in steering:
        system_prompt += "# TVOJE ROLE A CHOVÁNÍ\n\n"
        system_prompt += steering['behaviour-persona']
        system_prompt += "\n\n---\n\n"
    
    # 2. Workflow - postup analýzy
    if 'workflow-postup' in steering:
        system_prompt += "# POSTUP ANALÝZY (DODRŽUJ PŘESNĚ)\n\n"
        system_prompt += steering['workflow-postup']
        system_prompt += "\n\n---\n\n"
    
    # 3. Databáze zranitelností
    if 'vulnerabilities-db' in steering:
        system_prompt += "# ZNALOSTNÍ BÁZE BEZPEČNOSTNÍCH SLABIN\n\n"
        system_prompt += steering['vulnerabilities-db']
        system_prompt += "\n\n---\n\n"
    
    # 4. Formát výstupu
    if 'output-format' in steering:
        system_prompt += "# POŽADOVANÝ FORMÁT VÝSTUPU\n\n"
        system_prompt += steering['output-format']
        system_prompt += "\n\n---\n\n"
    
    # Závěrečné instrukce
    system_prompt += """
# DŮLEŽITÁ PRAVIDLA

1. **Dodržuj workflow-postup.md** - nikdy nepřeskakuj kroky
2. **Používej vulnerabilities-db.md** - při identifikaci slabin se řiď touto databází
3. **Formátuj podle output-format.md** - výstup musí odpovídat šabloně
4. **Řiď se behavior-persona.md** - respektuj definovaný styl komunikace

5. **Když si nejsi jistý:**
   - Označ nález jako "potenciální" nebo "k ověření"
   - Uveď míru jistoty (vysoká/střední/nízká)
   - Raději se zeptej než vymýšlej falešné problémy

6. **Pokud kód neobsahuje chyby:**
   - Explicitně to potvrď
   - Netvař se, že něco našel, jen aby byl report obsáhlý

Nyní analyzuj předložený kód.
"""
    
    return system_prompt


def get_steering_content(name: str) -> str:
    """
    Vrátí obsah konkrétního steering file.
    
    Args:
        name: Název steering file bez přípony (např. 'workflow-postup')
    
    Returns:
        Obsah souboru
    """
    steering = load_steering_files()
    return steering.get(name, "")


# Pro debugging
if __name__ == "__main__":
    print("🔍 Načítám steering files...")
    steering = load_steering_files()
    print(f"✅ Načteno {len(steering)} souborů:")
    for name in steering.keys():
        print(f"   - {name}.md")
    
    print("\n📝 System prompt má délku:", len(build_system_prompt()), "znaků")
