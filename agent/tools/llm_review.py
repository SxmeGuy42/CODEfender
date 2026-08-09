"""
LLM-based kontextová analýza bezpečnostních nálezů.
Používá LLM k interpretaci výstupů SAST nástrojů a hledání dalších problémů.
Řídí se steering files z .kiro/steering/.
"""

from typing import List, Optional
from ..state import SecurityFinding
from ..steering_loader import build_system_prompt, get_steering_content


def create_analysis_prompt(
    file_content: str,
    file_name: str,
    language: str,
    static_findings: List[SecurityFinding]
) -> str:
    """
    Vytvoří prompt pro LLM analýzu kódu podle steering files.
    Načte instrukce z workflow-postup.md, vulnerabilities-db.md a behaviour-persona.md.
    """
    
    # Načtení system promptu ze steering files
    system_prompt = build_system_prompt()
    
    # Shrnutí nálezů ze statických nástrojů
    findings_summary = ""
    if static_findings:
        findings_summary = "\n### Nálezy ze statických nástrojů:\n"
        for finding in static_findings[:10]:  # Omezit na prvních 10
            findings_summary += f"- [{finding.severity.upper()}] {finding.vulnerability_type} na řádku {finding.line_number}: {finding.description}\n"
    
    # Sestavení kompletního promptu
    prompt = f"""{system_prompt}

---

# SOUBOR K ANALÝZE

**Název souboru:** {file_name}
**Programovací jazyk:** {language}

**Kód:**
```{language}
{file_content}
```

{findings_summary}

---

# INSTRUKCE PRO TUTO ANALÝZU

1. Postupuj přesně podle kroků definovaných v sekci "POSTUP ANALÝZY"
2. Při identifikaci zranitelností používej znalostní bázi ze sekce "ZNALOSTNÍ BÁZE"
3. Pokud najdeš nové problémy (které statické nástroje nezachytily), uveď je ve formátu:

   - SEVERITY: [critical/high/medium/low/potential]
   - TYPE: [název typu zranitelnosti z databáze]
   - LINE: [číslo řádku]
   - DESCRIPTION: [stručný technický popis]
   - RECOMMENDATION: [konkrétní řešení podle databáze]
   - CONFIDENCE: [high/medium/low]

4. **Pokud kód neobsahuje žádné nové problémy kromě těch ze statických nástrojů**, napiš: "Žádné další problémy nebyly nalezeny."

5. **NIKDY si nevymýšlej zranitelnosti**, které v kódu nejsou.

Nyní proveď analýzu.
"""
    
    return prompt


def parse_llm_findings(
    llm_response: str,
    file_path: str,
    start_id: int = 1
) -> List[SecurityFinding]:
    """
    Parsuje odpověď LLM a extrahuje bezpečnostní nálezy.
    Hledá strukturované výstupy ve formátu definovaném v promptu.
    """
    findings = []
    current_finding = {}
    finding_id = start_id
    
    lines = llm_response.split('\n')
    
    for line in lines:
        line = line.strip()
        
        if line.startswith('- SEVERITY:'):
            # Začátek nového nálezu - uložit předchozí
            if current_finding:
                try:
                    finding = SecurityFinding(
                        id=finding_id,
                        severity=current_finding.get('severity', 'low'),
                        vulnerability_type=current_finding.get('type', 'Unknown'),
                        file_path=file_path,
                        line_number=current_finding.get('line'),
                        description=current_finding.get('description', ''),
                        recommendation=current_finding.get('recommendation', ''),
                        confidence=current_finding.get('confidence', 'medium'),
                        source='llm'
                    )
                    findings.append(finding)
                    finding_id += 1
                except Exception as e:
                    print(f"⚠️  Chyba při parsování LLM nálezu: {e}")
                
                current_finding = {}
            
            # Extrakce severity
            severity_text = line.split(':', 1)[1].strip().strip('[]').lower()
            current_finding['severity'] = severity_text
            
        elif line.startswith('- TYPE:'):
            current_finding['type'] = line.split(':', 1)[1].strip().strip('[]')
            
        elif line.startswith('- LINE:'):
            try:
                line_num = line.split(':', 1)[1].strip().strip('[]')
                # Pokusit se extrahovat první číslo
                import re
                numbers = re.findall(r'\d+', line_num)
                if numbers:
                    current_finding['line'] = int(numbers[0])
            except:
                current_finding['line'] = None
                
        elif line.startswith('- DESCRIPTION:'):
            current_finding['description'] = line.split(':', 1)[1].strip().strip('[]')
            
        elif line.startswith('- RECOMMENDATION:'):
            current_finding['recommendation'] = line.split(':', 1)[1].strip().strip('[]')
            
        elif line.startswith('- CONFIDENCE:'):
            conf_text = line.split(':', 1)[1].strip().strip('[]').lower()
            current_finding['confidence'] = conf_text
    
    # Uložit poslední nález
    if current_finding:
        try:
            finding = SecurityFinding(
                id=finding_id,
                severity=current_finding.get('severity', 'low'),
                vulnerability_type=current_finding.get('type', 'Unknown'),
                file_path=file_path,
                line_number=current_finding.get('line'),
                description=current_finding.get('description', ''),
                recommendation=current_finding.get('recommendation', ''),
                confidence=current_finding.get('confidence', 'medium'),
                source='llm'
            )
            findings.append(finding)
        except Exception as e:
            print(f"⚠️  Chyba při parsování posledního LLM nálezu: {e}")
    
    return findings


def merge_findings(
    static_findings: List[SecurityFinding],
    llm_findings: List[SecurityFinding]
) -> List[SecurityFinding]:
    """
    Sloučí nálezy ze statických nástrojů a LLM do jednoho seznamu.
    Odstraní duplikáty a přečísluje ID.
    """
    all_findings = []
    seen_signatures = set()
    
    # Přidat všechny statické nálezy
    for finding in static_findings:
        signature = (finding.vulnerability_type, finding.line_number, finding.description[:50])
        if signature not in seen_signatures:
            all_findings.append(finding)
            seen_signatures.add(signature)
    
    # Přidat LLM nálezy (pouze ty, co nejsou duplikáty)
    for finding in llm_findings:
        signature = (finding.vulnerability_type, finding.line_number, finding.description[:50])
        if signature not in seen_signatures:
            all_findings.append(finding)
            seen_signatures.add(signature)
    
    # Přečíslovat ID
    for idx, finding in enumerate(all_findings, start=1):
        finding.id = idx
    
    # Seřadit podle závažnosti
    severity_order = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3, 'potential': 4}
    all_findings.sort(key=lambda f: (severity_order.get(f.severity, 5), f.line_number or 0))
    
    return all_findings
