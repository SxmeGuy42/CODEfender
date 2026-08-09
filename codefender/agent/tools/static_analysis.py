"""
Nástroje pro statickou analýzu kódu pomocí SAST nástrojů.
Volá externí nástroje (Bandit, Semgrep, ESLint, Cppcheck) podle jazyka.
"""

import subprocess
import json
import tempfile
import os
from pathlib import Path
from typing import List, Dict, Optional
from ..state import SecurityFinding


def detect_language(file_content: str, file_name: str) -> str:
    """
    Detekuje programovací jazyk na základě přípony a obsahu souboru.
    """
    extension = Path(file_name).suffix.lower()
    
    extension_map = {
        '.py': 'python',
        '.php': 'php',
        '.js': 'javascript',
        '.ts': 'javascript',
        '.jsx': 'javascript',
        '.tsx': 'javascript',
        '.cpp': 'cpp',
        '.cc': 'cpp',
        '.cxx': 'cpp',
        '.c': 'cpp',
        '.h': 'cpp',
        '.hpp': 'cpp',
        '.sql': 'sql',
    }
    
    return extension_map.get(extension, 'unknown')


def run_bandit(file_path: str) -> List[SecurityFinding]:
    """
    Spustí Bandit (Python SAST nástroj) na daném souboru.
    Vrací seznam SecurityFinding objektů.
    """
    findings = []
    
    try:
        result = subprocess.run(
            ['bandit', '-f', 'json', file_path],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.stdout:
            data = json.loads(result.stdout)
            
            for idx, issue in enumerate(data.get('results', []), start=1):
                severity_map = {
                    'HIGH': 'high',
                    'MEDIUM': 'medium',
                    'LOW': 'low'
                }
                
                finding = SecurityFinding(
                    id=idx,
                    severity=severity_map.get(issue.get('issue_severity', 'LOW'), 'low'),
                    vulnerability_type=issue.get('test_id', 'Unknown'),
                    file_path=file_path,
                    line_number=issue.get('line_number'),
                    description=issue.get('issue_text', ''),
                    recommendation=f"CWE-{issue.get('issue_cwe', {}).get('id', 'N/A')}",
                    confidence=issue.get('issue_confidence', 'MEDIUM').lower(),
                    source='bandit'
                )
                findings.append(finding)
                
    except FileNotFoundError:
        print("⚠️  Bandit není nainstalován. Přeskakuji Python analýzu.")
    except subprocess.TimeoutExpired:
        print("⚠️  Bandit timeout - soubor je příliš velký.")
    except Exception as e:
        print(f"⚠️  Chyba při spuštění Bandit: {e}")
    
    return findings


def run_semgrep(file_path: str, language: str) -> List[SecurityFinding]:
    """
    Spustí Semgrep (vícejazykový SAST nástroj) na daném souboru.
    """
    findings = []
    
    try:
        # Použití bezpečnostních pravidel pro daný jazyk
        result = subprocess.run(
            ['semgrep', '--config=auto', '--json', file_path],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        if result.stdout:
            data = json.loads(result.stdout)
            
            for idx, issue in enumerate(data.get('results', []), start=1):
                severity_map = {
                    'ERROR': 'high',
                    'WARNING': 'medium',
                    'INFO': 'low'
                }
                
                finding = SecurityFinding(
                    id=idx,
                    severity=severity_map.get(issue.get('extra', {}).get('severity', 'INFO'), 'low'),
                    vulnerability_type=issue.get('check_id', 'Unknown'),
                    file_path=file_path,
                    line_number=issue.get('start', {}).get('line'),
                    description=issue.get('extra', {}).get('message', ''),
                    recommendation=issue.get('extra', {}).get('fix', 'Viz dokumentace Semgrep'),
                    confidence='high',
                    source='semgrep'
                )
                findings.append(finding)
                
    except FileNotFoundError:
        print("⚠️  Semgrep není nainstalován. Přeskakuji Semgrep analýzu.")
    except subprocess.TimeoutExpired:
        print("⚠️  Semgrep timeout - soubor je příliš velký.")
    except Exception as e:
        print(f"⚠️  Chyba při spuštění Semgrep: {e}")
    
    return findings


def run_eslint(file_path: str) -> List[SecurityFinding]:
    """
    Spustí ESLint s bezpečnostními pluginy na JavaScript/TypeScript souboru.
    """
    findings = []
    
    try:
        result = subprocess.run(
            ['npx', 'eslint', '--format=json', '--no-eslintrc', 
             '--plugin', 'security', file_path],
            capture_output=True,
            text=True,
            timeout=30,
            cwd=os.getcwd()
        )
        
        if result.stdout:
            data = json.loads(result.stdout)
            
            for file_result in data:
                for idx, message in enumerate(file_result.get('messages', []), start=1):
                    severity_map = {
                        2: 'high',  # error
                        1: 'medium',  # warning
                        0: 'low'
                    }
                    
                    finding = SecurityFinding(
                        id=idx,
                        severity=severity_map.get(message.get('severity', 1), 'medium'),
                        vulnerability_type=message.get('ruleId', 'Unknown'),
                        file_path=file_path,
                        line_number=message.get('line'),
                        description=message.get('message', ''),
                        recommendation='Viz ESLint dokumentace pro pravidlo',
                        confidence='high',
                        source='eslint'
                    )
                    findings.append(finding)
                    
    except FileNotFoundError:
        print("⚠️  ESLint není nainstalován. Přeskakuji JavaScript analýzu.")
    except subprocess.TimeoutExpired:
        print("⚠️  ESLint timeout - soubor je příliš velký.")
    except Exception as e:
        print(f"⚠️  Chyba při spuštění ESLint: {e}")
    
    return findings


def run_cppcheck(file_path: str) -> List[SecurityFinding]:
    """
    Spustí Cppcheck na C/C++ souboru.
    """
    findings = []
    
    try:
        result = subprocess.run(
            ['cppcheck', '--enable=all', '--template=gcc', '--quiet', file_path],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        # Cppcheck vypisuje na stderr
        if result.stderr:
            for idx, line in enumerate(result.stderr.strip().split('\n'), start=1):
                if ':' in line and ('error' in line or 'warning' in line):
                    parts = line.split(':')
                    if len(parts) >= 4:
                        finding = SecurityFinding(
                            id=idx,
                            severity='high' if 'error' in line else 'medium',
                            vulnerability_type='Cppcheck Detection',
                            file_path=file_path,
                            line_number=int(parts[1]) if parts[1].isdigit() else None,
                            description=':'.join(parts[3:]).strip(),
                            recommendation='Opravte problém podle typu detekce',
                            confidence='high',
                            source='cppcheck'
                        )
                        findings.append(finding)
                        
    except FileNotFoundError:
        print("⚠️  Cppcheck není nainstalován. Přeskakuji C++ analýzu.")
    except subprocess.TimeoutExpired:
        print("⚠️  Cppcheck timeout - soubor je příliš velký.")
    except Exception as e:
        print(f"⚠️  Chyba při spuštění Cppcheck: {e}")
    
    return findings


def analyze_file(file_content: str, file_name: str) -> tuple[str, List[SecurityFinding]]:
    """
    Hlavní funkce pro statickou analýzu souboru.
    Detekuje jazyk a spustí příslušné SAST nástroje.
    
    Returns:
        tuple: (detected_language, list_of_findings)
    """
    language = detect_language(file_content, file_name)
    all_findings = []
    
    # Uložení do dočasného souboru pro analýzu nástroji
    with tempfile.NamedTemporaryFile(
        mode='w',
        suffix=Path(file_name).suffix,
        delete=False,
        encoding='utf-8'
    ) as temp_file:
        temp_file.write(file_content)
        temp_path = temp_file.name
    
    try:
        # Spuštění nástrojů podle jazyka
        if language == 'python':
            all_findings.extend(run_bandit(temp_path))
            all_findings.extend(run_semgrep(temp_path, language))
            
        elif language == 'javascript':
            all_findings.extend(run_eslint(temp_path))
            all_findings.extend(run_semgrep(temp_path, language))
            
        elif language == 'php':
            all_findings.extend(run_semgrep(temp_path, language))
            
        elif language == 'cpp':
            all_findings.extend(run_cppcheck(temp_path))
            all_findings.extend(run_semgrep(temp_path, language))
            
        elif language == 'sql':
            all_findings.extend(run_semgrep(temp_path, language))
            
        else:
            # Pokus o generickou Semgrep analýzu
            all_findings.extend(run_semgrep(temp_path, language))
    
    finally:
        # Smazání dočasného souboru
        try:
            os.unlink(temp_path)
        except:
            pass
    
    return language, all_findings
