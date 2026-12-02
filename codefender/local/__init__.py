"""
Lokální (offline) režim CODEfenderu.

Model běží na počítači uživatele přes llama.cpp (`llama-server`), který
aplikace spouští jako podproces při startu a ukončuje se zavřením okna.
Po jednorázovém stažení runtime a modelu funguje bez internetu.

Analýza má tři vrstvy:
1. statické signatury (signatures.py, rules.py) - ručně psané, deterministické,
2. lokální model - ověří kandidáty a doplní další nálezy; dostává výtah ze
   znalostní báze (vulnerabilities-db.md + agent-vulnerabilities-db.md),
   odpovídá JSONem podle schématu,
3. report.py - report skládá aplikace sama přesně podle output-format.md.

Lokální režim do znalostní báze nezapisuje, jen z ní čte.
"""
