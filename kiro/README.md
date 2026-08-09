# kiro/ složka

Tato složka je určena **výhradně pro Kiro IDE konfiguraci**.

## Účel

- **hooks/** - Kiro IDE hooks (automatizace při událostech v IDE)
- **agents/** - Custom Kiro IDE agents (specializované sub-agenty)

## ⚠️ Důležité

**Tato složka NEOVLIVŇUJE chování CODEfender agenta!**

### Pro konfiguraci CODEfender agenta použij:
- **`steering/`** - Runtime instrukce pro CODEfender agenta
- **`codefender/`** - Implementace CODEfender aplikace

---

## Co jsou Kiro IDE hooks?

Hooks umožňují automatizovat akce při událostech v Kiro IDE:
- Po uložení souboru spustit linter
- Před commitem spustit testy
- Po vytvoření souboru spustit formatter

**Příklad hook souboru:**
```json
{
  "version": "v1",
  "hooks": [{
    "name": "Lint on Save",
    "trigger": "PostFileSave",
    "matcher": "\\.(py|js)$",
    "action": { 
      "type": "command", 
      "command": "eslint ." 
    }
  }]
}
```

## Co jsou Kiro IDE agents?

Custom agents jsou specializované agenty pro specifické úkoly v Kiro IDE:
- Code reviewer
- Test generator
- Documentation writer

Tyto agenty můžeš vyvolat pomocí `invoke_sub_agent` tool při práci v Kiro IDE.

---

## Můžu složku smazat?

**Ano**, pokud nepoužíváš Kiro IDE features (hooks, custom agents).

Složka `kiro/` je připravena pro budoucí použití, ale pokud pracuješ pouze s CODEfender aplikací samostatně, můžeš ji smazat:

```powershell
Remove-Item -Path "kiro" -Recurse -Force
```

---

## Historie

**Verze 3.0:**
- `.kiro/` přejmenováno na `kiro/` (bez tečky)
- Jasné oddělení od CODEfender konfigurace

**Účel:**
- Viditelná složka (ne skrytá s tečkou)
- Jasný název pro IDE konfiguraci
- Oddělená od CODEfender aplikace

---

Více informací: [docs/FINAL-STRUCTURE.md](../docs/FINAL-STRUCTURE.md)
