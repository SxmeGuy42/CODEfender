\---

inclusion: always

\---



### **Tech – technologický stack projektu**



#### **Vývojové prostředí**

* **Kiro IDE** – primární prostředí pro vývoj, steering files a spec-driven generování webové aplikace.
* **Git** – verzování projektu (steering soubory, kód agenta, testovací sada).



#### **Backend / logika agenta**

* **Python 3.11+** – hlavní jazyk pro backend agenta.
* **LangChain / LangGraph** – orchestrace agenta, stavový graf, tool-calling (volání SAST nástrojů, sestavení kontextu, formulace odpovědi).
* **python-dotenv** – správa API klíčů a citlivé konfigurace přes `.env` soubor (nikdy ne přímo v kódu nebo steering/knowledge souborech).



#### **Webové rozhraní (frontend)**

* **Chainlit** – lokálně hostovaná webová aplikace s chatovým rozhraním a podporou uploadu souborů (`cl.AskFileMessage`, `spontaneous\\\_file\\\_upload`).
* **`.chainlit/config.toml`** – konfigurace vzhledu (název aplikace, výchozí téma, barvy).
* **`public/theme.json` a vlastní CSS** – pokročilá úprava vzhledu (fonty, odstíny, styl chatových bublin).
* Aplikace běží lokálně příkazem `chainlit run app.py -w` na `localhost`.



#### **LLM / model**

* Volitelný přístup k modelu přes API: **Anthropic Claude**, **OpenAI GPT**, případně lokální model přes **Ollama**.
* Model musí být možné měnit bez zásahu do kódu agenta (např. přes konfigurační proměnnou / dropdown v UI).



#### **Statická analýza (SAST nástroje) podle jazyka**

|**JAZYK**|**NÁSTROJ**|
|-|-|
|Python|Bandit, Safety CLI (kontrola závislostí)|
|PHP|PHP\_CodeSniffer + phpcs-security-audit|
|JavaScript/TypeScript|ESLint + eslint-plugin-security, eslint-plugin-no-secrets|
|C/C++|Cppcheck, Flawfinder|
|Víceúčelové (všechny jazyky)|Semgrep|



* Node.js + npm jsou nutné pro běh ESLint toolchainu (JavaScript analýza).
* Nástroje se volají jako "tools" z LangGraph agenta nad dočasně uloženým nahraným souborem; jejich výstup (JSON/text) agent interpretuje pomocí LLM.



#### **Instalace závislostí (orientační)**

```bash
pip install chainlit langchain langgraph python-dotenv bandit semgrep
npm install --save-dev eslint eslint-plugin-security eslint-plugin-no-secrets
# Cppcheck a Flawfinder instalovat jako systémový balíček nebo přes správce balíčků
```



#### **Testovací prostředí**

* **`test\\\_cases/vulnerable/`** – kódy s úmyslně vloženými chybami.
* **`test\\\_cases/clean/`** – kódy bez chyb, pro ověření míry falešných poplachů.
* **`results/`** – výstupy testování a metriky (přesnost, rychlost, počet false positive/negative).



#### **Omezení a předpoklady**

* Celý systém běží lokálně, bez závislosti na cloudovém nasazení.
* Provoz nevyžaduje Docker ani Kubernetes – jde o jednoduchý lokální Python/Node.js runtime.
* Analýza je omezena na staticky analyzovatelný kód (žádné dynamické spouštění nahraného souboru z bezpečnostních důvodů).

