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

* **Gradio** – lokálně hostovaná webová aplikace s záložkovým rozhraním a podporou uploadu souborů.
* **`app_gradio.py`** – vstupní bod aplikace s definicí UI (záložky pro analýzu a vysvětlení nálezů).
* **Gradio Blocks API** – použito pro tvorbu vlastního layoutu s komponenty (File, Textbox, Markdown, Button).
* Aplikace běží lokálně příkazem `python app_gradio.py` na `localhost:8080`.



#### **LLM / model**

* Volitelný přístup k modelu přes API: **Anthropic Claude**, **OpenAI GPT**.
* API klíč se konfiguruje přímo v souboru `agent/graph.py` (konstanty `ANTHROPIC_API_KEY` nebo `OPENAI_API_KEY`).
* Model je možné změnit editací `create_llm()` funkce v `agent/graph.py`.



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
pip install gradio langchain langgraph python-dotenv bandit semgrep langchain-anthropic langchain-openai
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

