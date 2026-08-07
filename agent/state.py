"""
Stavový model pro CODEfender security agent.
Definuje strukturu dat procházejících grafem.
"""

from typing import TypedDict, List, Optional, Literal
from dataclasses import dataclass


@dataclass
class SecurityFinding:
    """Reprezentace jednoho bezpečnostního nálezu."""
    id: int
    severity: Literal["critical", "high", "medium", "low", "potential"]
    vulnerability_type: str
    file_path: str
    line_number: Optional[int]
    description: str
    recommendation: str
    confidence: Literal["high", "medium", "low"]
    source: str  # 'bandit', 'semgrep', 'eslint', 'cppcheck', 'llm'


class AgentState(TypedDict):
    """
    Stavový objekt procházející LangGraph grafem.
    Obsahuje veškeré informace o probíhající analýze.
    """
    
    # Vstupní data
    file_content: str
    file_name: str
    file_path: str
    
    # Identifikovaný kontext
    language: Optional[str]  # 'python', 'php', 'javascript', 'cpp', 'sql', 'unknown'
    framework: Optional[str]
    
    # Nálezy z jednotlivých kroků
    static_analysis_findings: List[SecurityFinding]
    llm_review_findings: List[SecurityFinding]
    all_findings: List[SecurityFinding]
    
    # Finální výstup
    report: Optional[str]
    summary: Optional[dict]
    
    # Metadata analýzy
    analysis_start_time: Optional[float]
    analysis_end_time: Optional[float]
    error: Optional[str]
    
    # Konverzační kontext (pro Chainlit)
    user_query: Optional[str]
    awaiting_user_input: bool
    clarification_needed: Optional[str]
