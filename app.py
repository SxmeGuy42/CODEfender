"""
CODEfender - Webové rozhraní pro bezpečnostní analýzu kódu.
Postaveno na Chainlit pro chatovací UI s podporou nahrávání souborů.
"""

import sys
import asyncio

# FIX pro Python 3.14 - nastavení event loop policy
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import chainlit as cl
from agent.graph import analyze_code
from agent.state import SecurityFinding
from typing import Optional


# Globální kontext konverzace
conversation_context = {}


@cl.on_chat_start
async def start():
    """
    Spuštěno při zahájení nové session.
    Zobrazí uvítací zprávu a instrukce.
    """
    await cl.Message(
        content="""# 🛡️ CODEfender - Bezpečnostní analýza kódu

Jsem bezpečnostní analytik kódu. Analyzuji nahraný kód a identifikuji bezpečnostní slabiny, chyby a potenciální rizika.

**Podporované jazyky:**
- Python (.py)
- PHP (.php)
- JavaScript/TypeScript (.js, .ts, .jsx, .tsx)
- C/C++ (.c, .cpp, .h, .hpp)
- SQL (.sql)

**Jak začít:**
Nahraj soubor s kódem pomocí tlačítka 📎 nebo přetažením souboru do chatu.
"""
    ).send()


@cl.on_message
async def main(message: cl.Message):
    """
    Zpracování zpráv od uživatele.
    Rozpoznává nahrané soubory, dotazy na vysvětlení, a požadavky na opravu.
    """
    
    # Kontrola nahraných souborů
    if message.elements:
        for element in message.elements:
            if isinstance(element, cl.File):
                await handle_file_upload(element)
                return
    
    # Zpracování textových zpráv
    user_input = message.content.strip()
    
    # Kontrola, zda uživatel žádá vysvětlení konkrétního problému
    if user_input.isdigit() or user_input.startswith("#"):
        await handle_finding_explanation(user_input)
        return
    
    # Kontrola, zda uživatel chce opravu kódu
    if any(keyword in user_input.lower() for keyword in ["oprav", "fix", "opravu", "opravený", "opravit"]):
        await handle_code_fix()
        return
    
    # Jinak - obecná odpověď
    await cl.Message(
        content="Pro analýzu nahraj soubor s kódem pomocí tlačítka 📎. Pokud chceš vysvětlení konkrétního nálezu, napiš jeho ID číslo."
    ).send()


async def handle_file_upload(file: cl.File):
    """
    Zpracování nahraného souboru - spuštění analýzy.
    """
    try:
        # Načtení obsahu souboru
        file_content = file.content.decode('utf-8')
        file_name = file.name
        
        # Uložení do kontextu
        conversation_context['last_file'] = {
            'name': file_name,
            'content': file_content,
            'findings': []
        }
        
        # Zobrazení "thinking" zprávy
        msg = cl.Message(content="")
        await msg.send()
        
        # Spuštění analýzy
        await msg.stream_token("🔍 Analyzuji soubor ")
        await msg.stream_token(f"**{file_name}**")
        await msg.stream_token("...\n\n")
        
        result = analyze_code(
            file_content=file_content,
            file_name=file_name,
            file_path=file_name
        )
        
        # Kontrola chyb
        if result.get('error'):
            await msg.stream_token(f"❌ **Chyba:** {result['error']}\n\n")
            if result.get('clarification_needed'):
                await msg.stream_token(result['clarification_needed'])
            await msg.update()
            return
        
        # Uložení nálezů do kontextu
        conversation_context['last_file']['findings'] = result.get('findings', [])
        conversation_context['last_file']['language'] = result.get('language', 'unknown')
        
        # Zobrazení reportu
        report = result.get('report', 'Nepodařilo se vygenerovat report.')
        await msg.stream_token(report)
        await msg.update()
        
    except UnicodeDecodeError:
        await cl.Message(
            content="❌ Nepodařilo se načíst soubor. Ujisti se, že je v textovém formátu (UTF-8)."
        ).send()
    except Exception as e:
        await cl.Message(
            content=f"❌ Došlo k chybě při analýze: {str(e)}"
        ).send()


async def handle_finding_explanation(finding_id: str):
    """
    Vysvětlení konkrétního bezpečnostního nálezu podle ID.
    """
    # Odstranění # pokud je přítomno
    finding_id = finding_id.lstrip('#')
    
    if not finding_id.isdigit():
        await cl.Message(
            content="❌ Neplatné ID. Napiš číslo nálezu z tabulky (např. 1, 2, 3...)."
        ).send()
        return
    
    finding_id = int(finding_id)
    
    # Získání nálezu z kontextu
    if 'last_file' not in conversation_context or not conversation_context['last_file'].get('findings'):
        await cl.Message(
            content="❌ Nejdřív nahraj soubor k analýze."
        ).send()
        return
    
    findings = conversation_context['last_file']['findings']
    finding = next((f for f in findings if f.id == finding_id), None)
    
    if not finding:
        await cl.Message(
            content=f"❌ Nález s ID {finding_id} nebyl nalezen. Zkontroluj tabulku nálezů."
        ).send()
        return
    
    # Vytvoření detailního vysvětlení
    severity_emoji = {
        "critical": "🔴",
        "high": "🟠",
        "medium": "🟡",
        "low": "🟢",
        "potential": "🟣"
    }
    
    explanation = f"""## {severity_emoji.get(finding.severity, '⚪')} Nález #{finding.id}: {finding.vulnerability_type}

**Závažnost:** {finding.severity.upper()}
**Řádek:** {finding.line_number or 'N/A'}
**Zdroj detekce:** {finding.source}

### 📝 Popis problému:
{finding.description}

### 🛡️ Jak opravit:
{finding.recommendation}

### 📚 Dodatečné informace:
"""
    
    # Přidání kontextového vysvětlení podle typu zranitelnosti
    vuln_type_lower = finding.vulnerability_type.lower()
    
    if 'sql' in vuln_type_lower and 'injection' in vuln_type_lower:
        explanation += """
**SQL Injection** je jedna z nejzávažnějších zranitelností webových aplikací. Umožňuje útočníkovi:
- Číst citlivá data z databáze
- Měnit nebo mazat záznamy
- V některých případech spouštět příkazy na serveru

**Příklad zranitelného kódu:**
```python
query = f"SELECT * FROM users WHERE id = {user_id}"  # NEBEZPEČNÉ!
cursor.execute(query)
```

**Správné řešení:**
```python
query = "SELECT * FROM users WHERE id = %s"
cursor.execute(query, (user_id,))  # BEZPEČNÉ - parametrizovaný dotaz
```
"""
    
    elif 'xss' in vuln_type_lower or 'cross-site scripting' in vuln_type_lower:
        explanation += """
**Cross-Site Scripting (XSS)** umožňuje útočníkovi vložit škodlivý JavaScript do webové stránky.
Může vést k:
- Krádeži cookies a session tokenů
- Phishingovým útokům
- Přesměrování na škodlivé stránky

**Ochrana:**
- Vždy escapuj výstup do HTML (použij `htmlspecialchars()` v PHP, `textContent` v JS)
- Nastav Content-Security-Policy header
- Validuj vstup na serveru
"""
    
    elif 'command' in vuln_type_lower and 'injection' in vuln_type_lower:
        explanation += """
**Command Injection** umožňuje útočníkovi spouštět libovolné příkazy na serveru.

**Ochrana:**
- Nikdy nepoužívej `eval()`, `exec()`, `system()` s uživatelským vstupem
- Pokud je nutné spouštět příkazy, použij bezpečné API bez shell interpretace
- Validuj vstup proti striktnímu whitelistu
"""
    
    elif 'hardcoded' in vuln_type_lower or 'secret' in vuln_type_lower:
        explanation += """
**Hardcoded Secrets** - hesla a API klíče v kódu jsou vážným bezpečnostním rizikem.

**Proč je to nebezpečné:**
- Secrets se dostanou do verzovacího systému (Git)
- Každý s přístupem ke kódu má přístup k citlivým údajům
- Těžké měnit bez úpravy kódu

**Správné řešení:**
- Ukládej secrets do proměnných prostředí (`.env` soubor)
- Použij vault systémy (AWS Secrets Manager, HashiCorp Vault)
- Nikdy necommituj `.env` soubor do Gitu (přidej do `.gitignore`)
"""
    
    else:
        explanation += f"Tento typ zranitelnosti vyžaduje pozornost. Více informací najdeš v dokumentaci ke standardu OWASP nebo CWE databázi."
    
    explanation += "\n\n**Chceš, abych ti poslal opravený kód?** (napiš 'oprav' nebo 'fix')"
    
    await cl.Message(content=explanation).send()


async def handle_code_fix():
    """
    Generování opravené verze kódu podle nálezů.
    """
    if 'last_file' not in conversation_context:
        await cl.Message(
            content="❌ Nejdřív nahraj soubor k analýze."
        ).send()
        return
    
    file_data = conversation_context['last_file']
    findings = file_data.get('findings', [])
    
    if not findings:
        await cl.Message(
            content="✅ V kódu nebyly nalezeny žádné problémy k opravě."
        ).send()
        return
    
    # Potvrzení před opravou
    await cl.Message(
        content=f"""⚠️ **Upozornění:**
Chystám se vygenerovat opravenou verzi souboru **{file_data['name']}** s opravami pro {len(findings)} nálezů.

Opravený kód je generován automaticky a **je nutné jej pečlivě zkontrolovat** před použitím v produkci.

Pokračovat? (napiš 'ano' pro potvrzení)
"""
    ).send()
    
    # V reálné implementaci bychom čekali na potvrzení
    # Pro zjednodušení pokračujeme rovnou
    
    # TODO: Implementace LLM generování opravené verze
    # Prozatím placeholder
    await cl.Message(
        content="🔧 Generování opraveného kódu je připraveno k implementaci. Tato funkce vyžaduje další LLM volání s promptem pro generování oprav."
    ).send()


@cl.on_chat_end
async def end():
    """
    Vyčištění při ukončení session.
    """
    conversation_context.clear()


if __name__ == "__main__":
    # Pro lokální vývoj
    import os
    from chainlit.cli import run_chainlit
    
    run_chainlit(__file__)
