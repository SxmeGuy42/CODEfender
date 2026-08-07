"""
CODEfender - Webové rozhraní pomocí Gradio
Jednodušší a stabilnější alternativa k Chainlit
"""

import gradio as gr
from agent.graph import analyze_code
import time

# Globální proměnné pro konverzační kontext
last_analysis_result = None


def analyze_file_content(file_obj):
    """Analyzuje nahraný soubor"""
    global last_analysis_result
    
    if file_obj is None:
        return "❌ Prosím nahraj soubor k analýze."
    
    try:
        # Načtení obsahu souboru
        file_path = file_obj.name
        file_name = file_path.split('\\')[-1].split('/')[-1]
        
        with open(file_path, 'r', encoding='utf-8') as f:
            file_content = f.read()
        
        # Status zpráva
        status = f"🔍 Analyzuji soubor **{file_name}**...\n\nČekej prosím, může to trvat 10-30 sekund..."
        
        # Spuštění analýzy
        result = analyze_code(
            file_content=file_content,
            file_name=file_name,
            file_path=file_name
        )
        
        # Uložení výsledku pro další interakce
        last_analysis_result = result
        
        # Vrácení reportu
        if result.get('error'):
            return f"❌ **Chyba při analýze:**\n\n{result['error']}"
        
        return result.get('report', 'Nepodařilo se vygenerovat report.')
        
    except UnicodeDecodeError:
        return "❌ Nepodařilo se načíst soubor. Ujisti se, že je v textovém formátu (UTF-8)."
    except Exception as e:
        return f"❌ Došlo k chybě: {str(e)}"


def explain_finding(finding_id):
    """Vysvětlí konkrétní nález podle ID"""
    global last_analysis_result
    
    if not last_analysis_result:
        return "❌ Nejdřív nahraj soubor k analýze."
    
    if not finding_id or not finding_id.strip().isdigit():
        return "❌ Prosím zadej číslo nálezu (například: 1, 2, 3...)"
    
    finding_id = int(finding_id.strip())
    findings = last_analysis_result.get('findings', [])
    
    finding = next((f for f in findings if f.id == finding_id), None)
    
    if not finding:
        return f"❌ Nález s ID {finding_id} nebyl nalezen."
    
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
    
    # Kontextové vysvětlení podle typu
    vuln_type_lower = finding.vulnerability_type.lower()
    
    if 'sql' in vuln_type_lower and 'injection' in vuln_type_lower:
        explanation += """
**SQL Injection** umožňuje útočníkovi manipulovat s databázovými dotazy.

**Správné řešení - parametrizované dotazy:**
```python
# Bezpečně
cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
```
"""
    elif 'xss' in vuln_type_lower:
        explanation += """
**Cross-Site Scripting (XSS)** umožňuje vložení škodlivého JavaScriptu.

**Ochrana:**
- Escapuj výstup (htmlspecialchars v PHP, textContent v JS)
- Nastav Content-Security-Policy header
"""
    elif 'command' in vuln_type_lower:
        explanation += """
**Command Injection** umožňuje spouštění příkazů na serveru.

**Ochrana:**
- Nepoužívej eval(), exec(), system() s uživatelským vstupem
- Validuj vstup proti whitelistu
"""
    
    return explanation


# Vytvoření Gradio rozhraní
with gr.Blocks(title="CODEfender - Bezpečnostní analýza kódu", theme=gr.themes.Soft()) as demo:
    
    gr.Markdown("""
    # 🛡️ CODEfender - Bezpečnostní analýza kódu
    
    AI agent pro automatickou detekci bezpečnostních slabin v kódu.
    
    **Podporované jazyky:** Python, PHP, JavaScript/TypeScript, C/C++, SQL
    """)
    
    with gr.Tab("📁 Analýza souboru"):
        gr.Markdown("### Nahraj soubor s kódem k analýze")
        
        file_input = gr.File(
            label="Vyber soubor",
            file_types=[".py", ".php", ".js", ".jsx", ".ts", ".tsx", ".cpp", ".c", ".h", ".hpp", ".sql"]
        )
        
        analyze_btn = gr.Button("🔍 Analyzovat", variant="primary", size="lg")
        
        output = gr.Markdown(label="Výsledky analýzy")
        
        analyze_btn.click(
            fn=analyze_file_content,
            inputs=[file_input],
            outputs=[output]
        )
    
    with gr.Tab("💡 Vysvětlení nálezu"):
        gr.Markdown("### Vysvětlení konkrétního bezpečnostního nálezu")
        gr.Markdown("Zadej číslo nálezu z tabulky (například: 1, 2, 3...)")
        
        finding_id_input = gr.Textbox(
            label="ID nálezu",
            placeholder="Například: 1"
        )
        
        explain_btn = gr.Button("📖 Vysvětlit", variant="primary")
        
        explanation_output = gr.Markdown(label="Detailní vysvětlení")
        
        explain_btn.click(
            fn=explain_finding,
            inputs=[finding_id_input],
            outputs=[explanation_output]
        )
    
    with gr.Tab("ℹ️ O aplikaci"):
        gr.Markdown("""
        ## 🛡️ CODEfender
        
        Bezpečnostní agent kombinující:
        - **Statické analyzátory:** Bandit, Semgrep, ESLint, Cppcheck
        - **LLM analýzu:** Kontextová analýza s Anthropic Claude / OpenAI GPT
        
        ### 🎯 Co agent detekuje:
        - SQL Injection
        - XSS (Cross-Site Scripting)
        - Command Injection
        - Buffer Overflow (C/C++)
        - Hardcoded Secrets
        - Broken Access Control
        - A další...
        
        ### 📝 Jak používat:
        1. Nahraj soubor s kódem
        2. Klikni na "Analyzovat"
        3. Projdi si report s nálezy
        4. Pro detaily zadej ID nálezu v záložce "Vysvětlení nálezu"
        
        ### ⚠️ Upozornění:
        Agent je akademický prototyp. Vždy ověř nálezy manuální kontrolou.
        """)

# Spuštění
if __name__ == "__main__":
    demo.launch(
        server_name="127.0.0.1",
        server_port=8080,
        share=False,
        show_error=True
    )
