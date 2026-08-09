"""
LangGraph orchestrace pro CODEfender security agent.
Definuje stavový graf pro analýzu bezpečnosti kódu.
"""

import time
from typing import Dict, Any
from langgraph.graph import StateGraph, END
from langchain_anthropic import ChatAnthropic
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage

from .state import AgentState, SecurityFinding
from .tools.static_analysis import analyze_file
from .tools.llm_review import (
    create_analysis_prompt,
    parse_llm_findings,
    merge_findings
)


# ========================================
# 🔑 KONFIGURACE API KLÍČE
# ========================================
# Pro lokální použití vlož svůj API klíč přímo sem:

ANTHROPIC_API_KEY = ""  # např: "sk-ant-api03-..."
# NEBO
OPENAI_API_KEY = ""  # např: "sk-..."

# ========================================


def create_llm():
    """
    Vytvoří LLM instanci.
    """
    if ANTHROPIC_API_KEY and ANTHROPIC_API_KEY != "tvůj-anthropic-klíč-zde":
        return ChatAnthropic(
            model="claude-3-5-sonnet-20241022", 
            temperature=0,
            api_key=ANTHROPIC_API_KEY
        )
    elif OPENAI_API_KEY and OPENAI_API_KEY != "":
        return ChatOpenAI(
            model="gpt-4o", 
            temperature=0,
            api_key=OPENAI_API_KEY
        )
    else:
        raise ValueError(
            "⚠️ API klíč není nastaven!\n\n"
            "Edituj soubor: agent/graph.py\n"
            "Najdi sekci 'KONFIGURACE API KLÍČE' (řádek ~20)\n"
            "A vlož svůj API klíč:\n"
            "  ANTHROPIC_API_KEY = 'sk-ant-...'\n"
            "  nebo\n"
            "  OPENAI_API_KEY = 'sk-...'\n"
        )


def identify_context_node(state: AgentState) -> AgentState:
    """
    Krok 1: Identifikuje programovací jazyk a kontext souboru.
    """
    print("🔍 Krok 1: Identifikace kontextu...")
    
    from .tools.static_analysis import detect_language
    
    language = detect_language(state["file_content"], state["file_name"])
    
    state["language"] = language
    state["analysis_start_time"] = time.time()
    
    if language == "unknown":
        state["error"] = f"Nepodporovaný typ souboru: {state['file_name']}"
        state["awaiting_user_input"] = True
        state["clarification_needed"] = "Nepodařilo se identifikovat programovací jazyk. Prosím upřesni typ souboru."
    
    print(f"   Detekovaný jazyk: {language}")
    
    return state


def static_analysis_node(state: AgentState) -> AgentState:
    """
    Krok 2: Spustí statickou analýzu pomocí SAST nástrojů.
    """
    print("🔧 Krok 2: Statická analýza...")
    
    if state.get("error"):
        return state
    
    language, findings = analyze_file(
        state["file_content"],
        state["file_name"]
    )
    
    state["static_analysis_findings"] = findings
    print(f"   Nalezeno {len(findings)} problémů statickými nástroji")
    
    return state


def llm_review_node(state: AgentState) -> AgentState:
    """
    Krok 3: LLM kontextová analýza nálezů.
    """
    print("🤖 Krok 3: LLM kontextová analýza...")
    
    if state.get("error"):
        return state
    
    try:
        llm = create_llm()
        
        # Vytvoření promptu
        prompt = create_analysis_prompt(
            state["file_content"],
            state["file_name"],
            state["language"],
            state["static_analysis_findings"]
        )
        
        # Volání LLM
        response = llm.invoke([HumanMessage(content=prompt)])
        llm_response_text = response.content
        
        # Parsování výstupu
        llm_findings = parse_llm_findings(
            llm_response_text,
            state["file_path"],
            start_id=len(state["static_analysis_findings"]) + 1
        )
        
        state["llm_review_findings"] = llm_findings
        print(f"   LLM našel {len(llm_findings)} dalších problémů")
        
        # Sloučení všech nálezů
        all_findings = merge_findings(
            state["static_analysis_findings"],
            llm_findings
        )
        
        state["all_findings"] = all_findings
        
    except Exception as e:
        print(f"⚠️  Chyba při LLM analýze: {e}")
        state["error"] = f"LLM analýza selhala: {str(e)}"
        state["all_findings"] = state["static_analysis_findings"]
    
    return state


def generate_report_node(state: AgentState) -> AgentState:
    """
    Krok 4: Generuje finální report přesně podle output-format.md ze steering files.
    """
    print("📊 Krok 4: Generování reportu...")
    
    if state.get("error") and not state.get("all_findings"):
        return state
    
    findings = state.get("all_findings", [])
    
    # Počítání podle závažnosti
    severity_counts = {
        "critical": 0,
        "high": 0,
        "medium": 0,
        "low": 0,
        "potential": 0
    }
    
    for finding in findings:
        severity_counts[finding.severity] = severity_counts.get(finding.severity, 0) + 1
    
    # Emoji pro závažnosti
    severity_emoji = {
        "critical": "🔴",
        "high": "🟠",
        "medium": "🟡",
        "low": "🟢",
        "potential": "🟣"
    }
    
    # ===== GENEROVÁNÍ REPORTU PODLE output-format.md =====
    
    if not findings:
        # FORMÁT: Souhrn pokud kód neobsahuje žádný problém
        report = f"""**{state['file_name']}** [{state['language']}]

✅ **Tento kód neobsahuje žádné chyby ani bezpečnostní rizika.**

Soubor byl analyzován statickými nástroji ({', '.join(set(f.source for f in state.get('static_analysis_findings', [])))}) i LLM kontextovou kontrolou.
"""
    else:
        # FORMÁT: Souhrn při nalezení problému
        report = f"""**{state['file_name']}** [{state['language']}]

**Celkový počet nálezů dle závažnosti:**
🔴 Kritická ➟ [{severity_counts['critical']}]
🟠 Vysoká ➟ [{severity_counts['high']}]
🟡 Střední ➟ [{severity_counts['medium']}]
🟢 Nízká ➟ [{severity_counts['low']}]

**Celkové hodnocení rizika:**
"""
        
        # Hodnocení rizika podle nejvyšší závažnosti
        if severity_counts['critical'] > 0:
            report += "🔴 **KRITICKÉ** – Soubor obsahuje kritické bezpečnostní chyby vyžadující okamžitou opravu.\n\n"
        elif severity_counts['high'] > 0:
            report += "🟠 **VYSOKÉ** – Soubor obsahuje závažné bezpečnostní problémy vyžadující rychlou nápravu.\n\n"
        elif severity_counts['medium'] > 0:
            report += "🟡 **STŘEDNÍ** – Soubor obsahuje bezpečnostní nedostatky vyžadující pozornost.\n\n"
        else:
            report += "🟢 **NÍZKÉ** – Byly nalezeny menší problémy nebo potenciální rizika.\n\n"
        
        # FORMÁT: Tabulka nálezů (podle output-format.md)
        report += "### 📋 Tabulka nálezů\n\n"
        report += "| 📌 ID | 📊 Závažnost | ⚠️ Typ nebezpečí | 🔍 Soubor ➟ řádek | ✏️ Popis | 🛡️ Doporučené řešení |\n"
        report += "|-------|-------------|-----------------|-------------------|---------|----------------------|\n"
        
        for finding in findings[:20]:  # Omezit na prvních 20
            severity_display = f"{severity_emoji.get(finding.severity, '⚪')} {finding.severity.capitalize()}"
            
            # Formát "soubor ➟ řádek"
            if finding.line_number:
                location = f"{state['file_name']} ➟ {finding.line_number}"
            else:
                location = state['file_name']
            
            # Zkrátit dlouhé texty pro tabulku
            desc = finding.description[:70] + "..." if len(finding.description) > 70 else finding.description
            rec = finding.recommendation[:70] + "..." if len(finding.recommendation) > 70 else finding.recommendation
            
            report += f"| {finding.id} | {severity_display} | {finding.vulnerability_type} | {location} | {desc} | {rec} |\n"
        
        if len(findings) > 20:
            report += f"\n*... a dalších {len(findings) - 20} nálezů*\n"
        
        # FORMÁT: Výzva k vysvětlení (podle output-format.md)
        report += "\n**Chceš vysvětlit typ nebezpečí a postup řešení konkrétního problému [stačí napsat ID]?**\n"
    
    state["report"] = report
    state["summary"] = {
        "total_findings": len(findings),
        "severity_counts": severity_counts,
        "language": state["language"]
    }
    state["analysis_end_time"] = time.time()
    
    elapsed = state["analysis_end_time"] - state.get("analysis_start_time", state["analysis_end_time"])
    print(f"✅ Analýza dokončena ({elapsed:.1f}s)")
    
    return state


def should_continue(state: AgentState) -> str:
    """
    Rozhoduje, zda pokračovat v analýze nebo čekat na vstup uživatele.
    """
    if state.get("awaiting_user_input"):
        return "end"
    if state.get("error") and not state.get("all_findings"):
        return "end"
    return "continue"


def create_security_graph() -> StateGraph:
    """
    Vytvoří a vrátí zkompilovaný LangGraph pro bezpečnostní analýzu.
    """
    # Vytvoření grafu
    workflow = StateGraph(AgentState)
    
    # Přidání nodes
    workflow.add_node("identify_context", identify_context_node)
    workflow.add_node("static_analysis", static_analysis_node)
    workflow.add_node("llm_review", llm_review_node)
    workflow.add_node("generate_report", generate_report_node)
    
    # Definice hran
    workflow.set_entry_point("identify_context")
    
    workflow.add_conditional_edges(
        "identify_context",
        should_continue,
        {
            "continue": "static_analysis",
            "end": END
        }
    )
    
    workflow.add_edge("static_analysis", "llm_review")
    workflow.add_edge("llm_review", "generate_report")
    workflow.add_edge("generate_report", END)
    
    # Kompilace
    return workflow.compile()


# Globální instance grafu
security_graph = create_security_graph()


def analyze_code(file_content: str, file_name: str, file_path: str = "") -> Dict[str, Any]:
    """
    Hlavní funkce pro analýzu kódu.
    Spustí LangGraph analýzu a vrátí výsledky.
    
    Args:
        file_content: Obsah souboru k analýze
        file_name: Název souboru
        file_path: Cesta k souboru (volitelné)
    
    Returns:
        Dict obsahující report a další metadata
    """
    initial_state: AgentState = {
        "file_content": file_content,
        "file_name": file_name,
        "file_path": file_path or file_name,
        "language": None,
        "framework": None,
        "static_analysis_findings": [],
        "llm_review_findings": [],
        "all_findings": [],
        "report": None,
        "summary": None,
        "analysis_start_time": None,
        "analysis_end_time": None,
        "error": None,
        "user_query": None,
        "awaiting_user_input": False,
        "clarification_needed": None
    }
    
    result = security_graph.invoke(initial_state)
    
    return {
        "report": result.get("report", ""),
        "summary": result.get("summary", {}),
        "findings": result.get("all_findings", []),
        "language": result.get("language", "unknown"),
        "error": result.get("error"),
        "clarification_needed": result.get("clarification_needed")
    }
