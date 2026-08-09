"""
CODEfender - Webové rozhraní pomocí Gradio
Jednodušší a stabilnější alternativa k Chainlit
"""

import gradio as gr
from agent.graph import analyze_code
import time

# Globální proměnné pro konverzační kontext
last_analysis_result = None


# ─────────────────────────────────────────────────────────────
# CRT TERMINÁL - vlastní CSS
# Okraje stránky = béžový case starého CRT monitoru
# Chatové/výstupní okno = černá obrazovka se zeleným písmem
# ─────────────────────────────────────────────────────────────
CRT_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Share+Tech+Mono&family=VT323&display=swap');

:root {
    --crt-case: #e8dfc2;
    --crt-case-dark: #cfc4a0;
    --crt-bezel: #8a7f5f;
    --crt-black: #0b0f0a;
    --crt-green: #33ff5b;
    --crt-green-dim: #1c8a35;
    --crt-green-glow: #7dffa0;
    --crt-text-outside: #3a331f;
}

/* Okraje stránky - béžový case CRT monitoru */
body, .gradio-container {
    background-color: var(--crt-case) !important;
}

.gradio-container * {
    font-family: 'Share Tech Mono', 'Courier New', monospace;
}

/* Nadpisy mimo terminál */
.gradio-container h1, .gradio-container h2, .gradio-container h3 {
    font-family: 'VT323', 'Courier New', monospace !important;
    color: var(--crt-text-outside) !important;
    letter-spacing: 1px;
}

.gradio-container p, .gradio-container li {
    color: var(--crt-text-outside) !important;
}

/* Panel se záložkami - jako plastový rám monitoru */
.tabs {
    background-color: var(--crt-case-dark) !important;
    border: 3px solid var(--crt-bezel) !important;
    border-radius: 10px !important;
}

.tab-nav button {
    color: var(--crt-text-outside) !important;
    font-family: 'Share Tech Mono', monospace !important;
}

.tab-nav button.selected {
    color: var(--crt-green-dim) !important;
    font-weight: bold;
}

/* Terminálová obrazovka - černé pozadí, zelené písmo */
.terminal-screen {
    background-color: var(--crt-black) !important;
    border: 6px solid #5b5338 !important;
    border-radius: 16px !important;
    padding: 22px !important;
    box-shadow:
        inset 0 0 40px rgba(51, 255, 91, 0.12),
        inset 0 0 4px rgba(0, 0, 0, 0.8),
        0 0 18px rgba(0, 0, 0, 0.35) !important;
    position: relative;
    overflow: hidden;
}

.terminal-screen textarea,
.terminal-screen .prose,
.terminal-screen span,
.terminal-screen p,
.terminal-screen li,
.terminal-screen strong,
.terminal-screen h1,
.terminal-screen h2,
.terminal-screen h3,
.terminal-screen table,
.terminal-screen td,
.terminal-screen th {
    color: var(--crt-green) !important;
    font-family: 'Share Tech Mono', 'Courier New', monospace !important;
    text-shadow: 0 0 3px var(--crt-green-glow);
}

.terminal-screen table, .terminal-screen th, .terminal-screen td {
    border-color: var(--crt-green-dim) !important;
}

/* Scanline efekt - simulace CRT řádkování */
.terminal-screen::before {
    content: "";
    position: absolute;
    top: 0; left: 0; right: 0; bottom: 0;
    background: repeating-linear-gradient(
        0deg,
        rgba(0, 0, 0, 0.25) 0px,
        rgba(0, 0, 0, 0.25) 1px,
        transparent 1px,
        transparent 3px
    );
    pointer-events: none;
    z-index: 2;
    border-radius: 10px;
}

/* Vstupní pole (ID nálezu, upload) - terminálový styl */
.terminal-input textarea,
.terminal-input input {
    background-color: var(--crt-black) !important;
    color: var(--crt-green) !important;
    font-family: 'Share Tech Mono', monospace !important;
    border: 2px solid var(--crt-green-dim) !important;
    caret-color: var(--crt-green) !important;
    text-shadow: 0 0 3px var(--crt-green-glow);
}

.terminal-input label span {
    color: var(--crt-text-outside) !important;
}

.terminal-file {
    background-color: var(--crt-black) !important;
    border: 2px dashed var(--crt-green-dim) !important;
}

.terminal-file * {
    color: var(--crt-green) !important;
}

/* Editor pro vložený kód - terminálový styl */
.terminal-code {
    background-color: var(--crt-black) !important;
    border: 2px solid var(--crt-green-dim) !important;
    border-radius: 8px !important;
}

.terminal-code textarea,
.terminal-code .cm-editor,
.terminal-code .cm-content,
.terminal-code .cm-line,
.terminal-code .cm-gutters {
    background-color: var(--crt-black) !important;
    color: var(--crt-green) !important;
    font-family: 'Share Tech Mono', 'Courier New', monospace !important;
    caret-color: var(--crt-green) !important;
    text-shadow: 0 0 3px var(--crt-green-glow);
}

.terminal-code .cm-cursor {
    border-left: 2px solid var(--crt-green) !important;
}

/* Tlačítka - retro terminálový vzhled */
.terminal-btn {
    background-color: var(--crt-black) !important;
    color: var(--crt-green) !important;
    font-family: 'Share Tech Mono', monospace !important;
    border: 2px solid var(--crt-green) !important;
    text-shadow: 0 0 5px var(--crt-green-glow) !important;
    transition: all 0.15s ease-in-out;
}

.terminal-btn:hover {
    background-color: var(--crt-green) !important;
    color: var(--crt-black) !important;
    box-shadow: 0 0 15px var(--crt-green-glow) !important;
}
"""


# Mapování jazyka (pro gr.Code) na výchozí přípony souboru
LANGUAGE_TO_EXTENSION = {
    "python": "vlozeny_kod.py",
    "php": "vlozeny_kod.php",
    "javascript": "vlozeny_kod.js",
    "typescript": "vlozeny_kod.ts",
    "cpp": "vlozeny_kod.cpp",
    "c": "vlozeny_kod.c",
    "sql": "vlozeny_kod.sql",
}


def _run_analysis(file_content: str, file_name: str) -> str:
    """Společná logika pro spuštění analýzy a vrácení reportu (soubor i vložený text)."""
    global last_analysis_result

    try:
        result = analyze_code(
            file_content=file_content,
            file_name=file_name,
            file_path=file_name
        )

        last_analysis_result = result

        if result.get('error'):
            return f"❌ **Chyba při analýze:**\n\n{result['error']}"

        return result.get('report', 'Nepodařilo se vygenerovat report.')

    except Exception as e:
        return f"❌ Došlo k chybě: {str(e)}"


def analyze_file_content(file_obj):
    """Analyzuje nahraný soubor"""

    if file_obj is None:
        return "❌ Prosím nahraj soubor k analýze."

    try:
        # Načtení obsahu souboru
        file_path = file_obj.name
        file_name = file_path.split('\\')[-1].split('/')[-1]

        with open(file_path, 'r', encoding='utf-8') as f:
            file_content = f.read()

        return _run_analysis(file_content, file_name)

    except UnicodeDecodeError:
        return "❌ Nepodařilo se načíst soubor. Ujisti se, že je v textovém formátu (UTF-8)."
    except Exception as e:
        return f"❌ Došlo k chybě: {str(e)}"


def analyze_pasted_code(code_text, language):
    """Analyzuje kód vložený přímo do textového pole (napsaný nebo zkopírovaný)."""

    if not code_text or not code_text.strip():
        return "❌ Prosím vlož nebo napiš kód k analýze."

    file_name = LANGUAGE_TO_EXTENSION.get(language, "vlozeny_kod.txt")

    return _run_analysis(code_text, file_name)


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


# Vytvoření Gradio rozhraní - CRT terminál na béžovém monitoru
with gr.Blocks(title="CODEfender - Bezpečnostní analýza kódu") as demo:

    gr.Markdown("""
    # 🛡️ CODEfender ── TERMINAL v3.1
    
    AI agent pro automatickou detekci bezpečnostních slabin v kódu.
    
    **Podporované jazyky:** Python, PHP, JavaScript/TypeScript, C/C++, SQL
    """)
    
    with gr.Tab("📁 Analýza souboru"):
        gr.Markdown("### > Nahraj soubor s kódem k analýze_")
        
        file_input = gr.File(
            label="Vyber soubor",
            file_types=[".py", ".php", ".js", ".jsx", ".ts", ".tsx", ".cpp", ".c", ".h", ".hpp", ".sql"],
            elem_classes=["terminal-file"]
        )
        
        analyze_btn = gr.Button("🔍 ANALYZOVAT", variant="primary", size="lg", elem_classes=["terminal-btn"])
        
        output = gr.Markdown(label="Výsledky analýzy", elem_classes=["terminal-screen"])
        
        analyze_btn.click(
            fn=analyze_file_content,
            inputs=[file_input],
            outputs=[output]
        )

    with gr.Tab("⌨️ Vložit kód"):
        gr.Markdown("### > Napiš nebo vlož kód (Ctrl+V) k analýze_")

        code_language = gr.Dropdown(
            label="Jazyk kódu",
            choices=["python", "php", "javascript", "typescript", "cpp", "c", "sql"],
            value="python",
            elem_classes=["terminal-input"]
        )

        code_input = gr.Code(
            label="Kód k analýze",
            language="python",
            lines=18,
            elem_classes=["terminal-code"]
        )

        # Přepnutí zvýraznění syntaxe v editoru podle vybraného jazyka
        code_language.change(
            fn=lambda lang: gr.Code(language=lang),
            inputs=[code_language],
            outputs=[code_input]
        )

        analyze_pasted_btn = gr.Button("🔍 ANALYZOVAT", variant="primary", size="lg", elem_classes=["terminal-btn"])

        pasted_output = gr.Markdown(label="Výsledky analýzy", elem_classes=["terminal-screen"])

        analyze_pasted_btn.click(
            fn=analyze_pasted_code,
            inputs=[code_input, code_language],
            outputs=[pasted_output]
        )

    with gr.Tab("💡 Vysvětlení nálezu"):
        gr.Markdown("### > Vysvětlení konkrétního bezpečnostního nálezu_")
        gr.Markdown("Zadej číslo nálezu z tabulky (například: 1, 2, 3...)")
        
        finding_id_input = gr.Textbox(
            label="ID nálezu",
            placeholder="_",
            elem_classes=["terminal-input"]
        )
        
        explain_btn = gr.Button("📖 VYSVĚTLIT", variant="primary", elem_classes=["terminal-btn"])
        
        explanation_output = gr.Markdown(label="Detailní vysvětlení", elem_classes=["terminal-screen"])
        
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
        show_error=True,
        theme=gr.themes.Monochrome(),
        css=CRT_CSS
    )
