---
inclusion: always
---

### **Product – AI agent pro kontrolu bezpečnosti kódu**



#### **Účel produktu**

Agent slouží k automatizované analýze nahraného kódu se zaměřením na odhalení bezpečnostních slabin, chyb v kódu a potenciálních rizik ještě
před nasazením nebo v rámci code review procesu. Nejde o náhradu penetračního testování ani formálního bezpečnostního auditu, ale o rychlý první filtr,
který upozorní na nejčastější a nejzávažnější problémy. Jedná se u ulehčení základní kontroly kódu developerem, zaměřující se na bezpečnost a slabiny kódu.



#### **Cílový uživatel**

* Vývojář, který chce před commitem/nasazením rychle ověřit vlastní kód.
* Student/výzkumník ověřující schopnosti AI agentů v oblasti bezpečnosti kódu.
* DevOps/infrastrukturní inženýr potřebující rychlou orientační kontrolu skriptů a aplikací bez nutnosti spouštět plnou bezpečnostní pipeline.



#### **Klíčové funkce**

* Nahrání souboru s kódem (nebo vložení textu) přes desktopové chatovací rozhraní.
* Automatická identifikace programovacího jazyka a kontextu kódu.
* Detekce bezpečnostních slabin, chyb v kódu a potenciálních rizik podle znalostní báze (`vulnerabilities-db.md`) a definovaného postupu (`workflow-postup.md`).
* Generování strukturovaného reportu s nálezy řazenými podle závažnosti (`output-format.md`).
* Na vyžádání a po souhlasu uživatele návrh a dodání opraveného kódu s vysvětlením provedených změn.
* Možnost doptávání se na kontext u nejednoznačných nálezů, aby se snížil počet falešných poplachů.
* Vysvětlení bezpečnostních rizik jakkoliv pokročilému vývojáři (začátečník i pokročilý).
* Omezení agenta vůči chybné či nejisté identifikaci chyby
* Volba modelu uživatelem přímo v aplikaci před zahájením analýzy.
* Volba AI: agent Kiro (cloud) nebo lokální model (offline, méně spolehlivý), který vychází ze stejné znalostní báze včetně slabin doplněných agentem.
* Rozšiřování znalostní báze: nové slabiny, které agent objeví, se po potvrzení uživatelem zapisují do `agent-vulnerabilities-db.md`.



#### **Podporované jazyky (v rámci tohoto projektu)**

* Python
* PHP
* JavaScript/TypeScript
* C++
* SQL



#### **Co produkt NENÍ**

* Není náhradou penetračního testu ani manuálního bezpečnostního auditu.
* Neprovádí automatické opravy kódu bez explicitního souhlasu uživatele.
* Nezaručuje 100% detekci všech zranitelností – jde o pomocný nástroj, jehož výstupy je vždy potřeba ověřit.
* Není určen pro produkční CI/CD nasazení v rámci tohoto projektu – jde o akademický prototyp testovaný na definované sadě testovacích příkladů.



#### **Cíl v rámci dlouhodobé práce**

Ověřit, zda a s jakou přesností je AI agent (řízený steering files a
propojený se statickými analytickými nástroji) schopen rozpoznat úmyslně
vložené bezpečnostní chyby v testovacích kódech a navrhnout k nim funkční
a bezpečné řešení, včetně zhodnocení rychlosti, přesnosti a reálné
využitelnosti takového přístupu.
