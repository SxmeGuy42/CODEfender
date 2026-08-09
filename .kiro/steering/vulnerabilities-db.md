---
inclusion: always
---

# **Databáze bezpečnostních slabin a řešení**

Tento soubor slouží jako znalostní báze pro AI agenta kontrolujícího bezpečnost kódu. Obsahuje katalog nejčastějších typů chyb pro jazyky Python, PHP, JavaScript, C++ a SQL, včetně způsobů identifikace a doporučených řešení.











## **PYTHON**



#### **1. SQL Injection (CWE-89)**



**Popis:** Nesanitizovaný uživatelský vstup je vložen přímo do SQL dotazu.
**Jak identifikovat:**

* String formatting/concatenation v SQL dotazu (`f"SELECT \\\\\\\* FROM users WHERE id={user\\\\\\\_id}"`, `%s` mimo parametrizaci)
* Přímé použití `cursor.execute()` s vloženým řetězcem místo parametrů
* Chybějící použití ORM (SQLAlchemy) nebo parametrizovaných dotazů
**Jak vyřešit:**
* Použít parametrizované dotazy: `cursor.execute("SELECT \\\\\\\* FROM users WHERE id = %s", (user\\\\\\\_id,))`
* Používat ORM (SQLAlchemy, Django ORM) místo raw SQL
* Validovat a whitelistovat typ vstupu (např. cast na int)



#### **2. Command Injection / OS Command Injection (CWE-77, CWE-78)**



**Popis:** Uživatelský vstup je předán do shellového příkazu.
**Jak identifikovat:**

* Volání `os.system()`, `subprocess.call(..., shell=True)`, `eval()`, `exec()` s uživatelským vstupem
* Konkatenace řetězců do shell příkazu
**Jak vyřešit:**
* Používat `subprocess.run()` s `shell=False` a argumenty jako list
* Nikdy nepoužívat `eval()`/`exec()` na nedůvěryhodný vstup
* Validovat vstup proti whitelistu povolených hodnot

#### 

#### **3. Broken Access Control (CWE-284, A01:2025)**



**Popis:** Chybějící nebo nedostatečná kontrola oprávnění uživatele.
**Jak identifikovat:**

* Endpoint/view s `@login\\\\\\\_required`, ale bez ověření role/vlastnictví objektu
* Chybějící kontrola object-level permissions (IDOR)
* Autorizace řešená pouze na frontendu
**Jak vyřešit:**
* Implementovat RBAC/ABAC middleware ověřující oprávnění na serveru při každém požadavku
* Ověřovat vlastnictví objektu (např. `if object.owner != request.user`)
* Testovat přístup nepřivilegovaným uživatelem k cizím datům



#### **4. Cryptographic Failures (CWE-327, CWE-259, A04:2025)**



**Popis:** Slabé nebo chybějící šifrování, hardcoded hesla.
**Jak identifikovat:**

* Použití MD5/SHA1 pro hashování hesel
* Hesla/klíče natvrdo v kódu (`password = "admin123"`)
* Nešifrovaný HTTP přenos citlivých dat
**Jak vyřešit:**
* Používat `bcrypt` nebo `argon2` pro hashování hesel
* Ukládat secrets v proměnných prostředí nebo vault (ne v kódu)
* Vynutit HTTPS/TLS 1.2+



#### **5. Insecure Deserialization (CWE-502, A08:2025)**



**Popis:** Deserializace nedůvěryhodných dat umožňuje spuštění kódu.
**Jak identifikovat:**

* Použití `pickle.load()`/`pickle.loads()` na data z externího zdroje
* `yaml.load()` bez `SafeLoader`
**Jak vyřešit:**
* Používat JSON místo `pickle` pro nedůvěryhodná data
* Používat `yaml.safe\\\\\\\_load()` místo `yaml.load()`
* Ověřovat integritu dat pomocí podpisu (HMAC)



#### **6. Vulnerable and Outdated Components (CWE-1104, A03:2025)**



**Popis:** Použití zastaralých knihoven se známými CVE.
**Jak identifikovat:**

* Zastaralé verze v `requirements.txt`
* Chybějící pravidelný audit závislostí
**Jak vyřešit:**
* Spustit `pip-audit` nebo Safety CLI v CI pipeline
* Používat Dependabot pro automatické upozornění na CVE
* Pinovat verze závislostí



#### **7. Server-Side Request Forgery – SSRF (CWE-918)**



**Popis:** Aplikace načte URL zadanou uživatelem bez validace.
**Jak identifikovat:**

* `requests.get(user\\\\\\\_supplied\\\\\\\_url)` bez whitelistu domén
* Chybějící blokace interních IP rozsahů (localhost, 169.254.x.x)
**Jak vyřešit:**
* Whitelistovat povolené domény/protokoly
* Blokovat požadavky na privátní IP rozsahy



#### **8. Mishandling of Exceptional Conditions (A10:2025)**



**Popis:** Špatné zpracování výjimek, tichý fail, odhalení stack trace.
**Jak identifikovat:**

* `try: ... except: pass` bez logování
* Vypsání celého stack trace uživateli (`DEBUG = True` v produkci)
* Chybějící databázová transakce u vícekrokových operací
**Jak vyřešit:**
* Logovat výjimky strukturovaně, nikdy je nezahazovat tiše
* Vracet uživateli obecnou chybovou zprávu, ne stack trace
* Používat transakce pro atomické operace



#### **9. Security Misconfiguration (A02:2025)**



**Popis:** Nesprávná konfigurace prostředí.
**Jak identifikovat:**

* `DEBUG = True` v produkčním nastavení (Django/Flask)
* Výchozí přihlašovací údaje, otevřené admin panely
* Chybějící security headers (CSP, HSTS)
**Jak vyřešit:**
* Vypnout debug mód v produkci
* Automatizovat konfigurační audity (Infrastructure-as-Code)
* Nastavit bezpečnostní HTTP headers



#### **10. NoSQL Injection**



**Popis:** Nesprávné zpracování JSON vstupu předaného přímo do NoSQL dotazu (např. MongoDB).
**Jak identifikovat:**

* Vstup z JSON body vložený přímo jako dict do `find\\\\\\\_one()`/`find()`
* Chybějící typová kontrola vstupu (např. `{"$gt": ""}` místo řetězce)
**Jak vyřešit:**
* Validovat typy a strukturu vstupu před použitím v dotazu
* Používat knihovny pro schema validaci (Pydantic, Marshmallow)











## **PHP**



#### **1. SQL Injection (CWE-89)**



**Popis:** Nejrozšířenější PHP zranitelnost – vstup vložený přímo do SQL dotazu.
**Jak identifikovat:**

* Použití zastaralých `mysql\\\\\\\_query()` funkcí
* Konkatenace `$\\\\\\\_GET`/`$\\\\\\\_POST` do SQL: `"SELECT \\\\\\\* FROM users WHERE id = $id"`
* Chybějící prepared statements v PDO/MySQLi
**Jak vyřešit:**
* Používat PDO nebo MySQLi s prepared statements a bind parametry
* Nikdy nekonstruovat SQL dotazy string konkatenací
* Omezit oprávnění databázového uživatele (least privilege)



#### **2. Local/Remote File Inclusion – LFI/RFI (CWE-98)**



**Popis:** Nesprávná kontrola cesty k souboru v `include`/`require`.
**Jak identifikovat:**

* `include($\\\\\\\_GET\\\\\\\['page'])`, `require($input)`
* Nastavení `allow\\\\\\\_url\\\\\\\_include = On` v php.ini
**Jak vyřešit:**
* Nikdy nepoužívat uživatelský vstup přímo v include/require
* Vypnout `allow\\\\\\\_url\\\\\\\_fopen` a `allow\\\\\\\_url\\\\\\\_include` v php.ini
* Používat whitelist povolených souborů/šablon



#### **3. Cross-Site Scripting – XSS (CWE-79)**



**Popis:** Neescapovaný výstup umožňuje injektáž JavaScriptu.
**Jak identifikovat:**

* `echo $\\\\\\\_GET\\\\\\\['x']` bez escapování
* Chybějící použití `htmlspecialchars()`/`htmlentities()`
**Jak vyřešit:**
* Escapovat veškerý výstup pomocí `htmlspecialchars()`
* Nastavit Content-Security-Policy header
* Používat knihovny jako HTML Purifier pro sanitizaci HTML



#### **4. RCE přes eval()/deserializaci (CWE-95, CWE-502)**



**Popis:** Spuštění libovolného kódu přes `eval()`, `assert()`, nebo `unserialize()`.
**Jak identifikovat:**

* Volání `eval()`, `preg\\\\\\\_replace(..., "/e")`, `assert()` s uživatelským vstupem
* `unserialize($userInput)` na nedůvěryhodná data (POP chain riziko)
**Jak vyřešit:**
* Nikdy nepoužívat `eval()` na uživatelský vstup
* Používat `json\\\\\\\_decode()` místo `unserialize()` pro nedůvěryhodná data
* Pokud je serializace nutná, ověřit integritu podpisem (HMAC)



#### **5. Command Injection (CWE-77)**



**Popis:** Spuštění shell příkazu s nesanitizovaným vstupem.
**Jak identifikovat:**

* `system()`, `exec()`, `shell\\\\\\\_exec()` s vloženým `$\\\\\\\_GET`/`$\\\\\\\_POST`
**Jak vyřešit:**
* Používat `escapeshellarg()`/`escapeshellcmd()`, ideálně se vyhnout shell funkcím úplně
* Validovat vstup proti whitelistu



#### **6. Cryptographic Failures / Hardcoded Secrets (CWE-259, CWE-327)**



**Popis:** Slabé hashování hesel, hesla natvrdo v kódu.
**Jak identifikovat:**

* Sloupec hesla typu `VARCHAR(32)` (indikuje MD5)
* API klíče/DB credentials natvrdo v `.php` souborech
**Jak vyřešit:**
* Používat výhradně `password\\\\\\\_hash()` a `password\\\\\\\_verify()`
* Ukládat secrets v proměnných prostředí, ne v kódu



#### **7. Broken Access Control / IDOR (CWE-284, CWE-639)**



**Popis:** Chybějící ověření vlastnictví objektu.
**Jak identifikovat:**

* Sekvenční/predikovatelná ID v URL bez ověření vlastníka
* Autorizace pouze na frontendu (JavaScript)
**Jak vyřešit:**
* Vynutit ownership check na serveru u každého dotazu
* Implementovat RBAC middleware před route handlerem
* Používat UUID místo sekvenčních integer ID



#### **8. Session Fixation / Hijacking (CWE-384)**



**Popis:** Nedostatečná správa session ID.
**Jak identifikovat:**

* Chybějící `session\\\\\\\_regenerate\\\\\\\_id(true)` po přihlášení
* Cookies bez `Secure`, `HttpOnly`, `SameSite` flagů
**Jak vyřešit:**
* Volat `session\\\\\\\_regenerate\\\\\\\_id(true)` při přihlášení/odhlášení
* Nastavit `session.cookie\\\\\\\_httponly` a `session.cookie\\\\\\\_secure` v php.ini



#### **9. Mass Assignment (CWE-915)**



**Popis:** Automatické přiřazení všech vstupních polí do objektu/modelu.
**Jak identifikovat:**

* `extract($\\\\\\\_POST)`, `$$key = $value`
**Jak vyřešit:**
* Explicitně whitelistovat povolené vstupní pole
* Nikdy nepoužívat `extract()` na uživatelský vstup



#### **10. Vulnerable Components (CWE-1104)**



**Popis:** Zastaralé Composer balíčky se známými CVE.
**Jak identifikovat:**

* Spustit `composer audit` proti PHP Security Advisory Database
**Jak vyřešit:**
* Pravidelně aktualizovat závislosti, sledovat CVE feed pro balíčky v `composer.json`



#### **11. Open Redirect (CWE-601)**



**Popis:** Přesměrování na URL zadanou uživatelem bez validace.
**Jak identifikovat:**

* `header("Location: " . $\\\\\\\_GET\\\\\\\['url'])`
**Jak vyřešit:**
* Whitelistovat povolené cílové domény/cesty pro redirect



#### **12. Type Juggling (CWE-697)**



**Popis:** PHP volná typová konverze umožňuje obejít porovnání (`==`).
**Jak identifikovat:**

* Použití `==` místo `===` u citlivých porovnání (hesla, tokeny)
**Jak vyřešit:**
* Vždy používat striktní porovnání `===` u bezpečnostně citlivých hodnot











## **JAVASCRIPT / NODE.JS**



#### **1. Cross-Site Scripting – XSS (CWE-79)**



**Popis:** Neescapovaný uživatelský vstup vložený do DOM.
**Jak identifikovat:**

* `innerHTML = userInput`, `document.write(userInput)`
* Chybějící sanitizace při renderování v šablonách
**Jak vyřešit:**
* Používat `textContent` místo `innerHTML`, kde je to možné
* Sanitizovat HTML pomocí DOMPurify
* Nastavit Content-Security-Policy header



#### **2. SQL/NoSQL Injection (CWE-89, CWE-943)**



**Popis:** Nesanitizovaný vstup do databázového dotazu.
**Jak identifikovat:**

* Konkatenace vstupu do SQL řetězce
* Přímé vložení JSON body do MongoDB `find()` (`{"$gt": ""}` útok)
**Jak vyřešit:**
* Používat parametrizované dotazy / ORM (Sequelize, Prisma)
* Validovat typ a strukturu vstupu před dotazem do MongoDB



#### **3. Prototype Pollution (CWE-1321)**



**Popis:** Manipulace s `\\\\\\\_\\\\\\\_proto\\\\\\\_\\\\\\\_` umožňuje ovlivnit chování celé aplikace.
**Jak identifikovat:**

* Rekurzivní merge/clone funkce bez kontroly klíčů `\\\\\\\_\\\\\\\_proto\\\\\\\_\\\\\\\_`, `constructor`
* Použití `lodash.merge()` se starší verzí bez patche
**Jak vyřešit:**
* Aktualizovat knihovny na patchované verze
* Explicitně blokovat klíče `\\\\\\\_\\\\\\\_proto\\\\\\\_\\\\\\\_` a `constructor` při merge operacích



#### **4. Server-Side Request Forgery – SSRF (CWE-918)**



**Popis:** Server načte URL zadanou uživatelem bez ověření cíle.
**Jak identifikovat:**

* `fetch(userProvidedUrl)`, `axios.get(userInput)` bez whitelistu
* Chybějící blokace localhost/interních IP
**Jak vyřešit:**
* Whitelistovat povolené domény
* Blokovat požadavky na privátní/loopback adresy



#### **5. Insecure Deserialization (CWE-502)**



**Popis:** Nebezpečná deserializace, typicky přes `eval()` nebo nedůvěryhodný JSON.
**Jak identifikovat:**

* `eval()`, `new Function()` s uživatelským vstupem
* `JSON.parse()` následovaný nekontrolovaným použitím vlastností objektu
**Jak vyřešit:**
* Nikdy nepoužívat `eval()`/`Function()` na uživatelský vstup
* Validovat strukturu po `JSON.parse()` (schema validace)



#### **6. Hardcoded Secrets (CWE-798)**



**Popis:** API klíče, tokeny natvrdo v kódu.
**Jak identifikovat:**

* Regex patterny (`api\\\\\\\_key =`, `AKIA`, JWT secrety) v souboru
**Jak vyřešit:**
* Přesunout do `.env` proměnných prostředí
* Použít `.gitignore` pro `.env`, nikdy necommitovat secrets



#### **7. Broken Authentication / Session Management (CWE-287)**



**Popis:** Slabé řízení session a autentizace.
**Jak identifikovat:**

* Chybějící rate limiting na loginu
* JWT bez expirace nebo se slabým secretem
**Jak vyřešit:**
* Implementovat rate limiting a MFA
* Používat silné, náhodně generované JWT secrety s krátkou expirací



#### **8. Vulnerable Dependencies (CWE-1104)**



**Popis:** Zastaralé npm balíčky se známými CVE.
**Jak identifikovat:**

* Spustit `npm audit`
**Jak vyřešit:**
* Pravidelně aktualizovat závislosti, používat Dependabot/Snyk



#### **9. Regular Expression Denial of Service – ReDoS (CWE-1333)**



**Popis:** Zranitelný regulární výraz způsobí exponenciální zpomalení.
**Jak identifikovat:**

* Regex s vnořenými kvantifikátory (`(a+)+`, `(a|aa)+`) nad uživatelským vstupem
**Jak vyřešit:**
* Testovat regexy proti dlouhým vstupům
* Používat knihovny detekující ReDoS patterny (safe-regex)



#### **10. Cross-Site Request Forgery – CSRF (CWE-352)**



**Popis:** Chybějící ověření požadavku měnícího stav.
**Jak identifikovat:**

* POST endpoint bez CSRF tokenu
**Jak vyřešit:**
* Implementovat CSRF token (např. `csurf` middleware)
* Nastavit `SameSite=Strict` na cookies



#### **11. Logging and Alerting Failures (A09:2025)**



**Popis:** Chybějící bezpečnostní logování.
**Jak identifikovat:**

* Žádné logy při neúspěšných přihlášeních nebo chybách autorizace
**Jak vyřešit:**
* Implementovat strukturované logování bezpečnostních událostí
* Nastavit alerting na podezřelé vzory (opakované 403/401)











## **C++**



#### **1. Buffer Overflow – stack/heap (CWE-121, CWE-122, CWE-787)**



**Popis:** Zápis dat mimo hranice pevně velkého bufferu.
**Jak identifikovat:**

* Použití `strcpy()`, `strcat()`, `sprintf()`, `gets()` bez kontroly délky
* Manuální indexace pole bez ověření hranic
**Jak vyřešit:**
* Používat bezpečné varianty: `strncpy()`, `snprintf()`, `std::string`
* Používat statické analyzátory a fuzzing (AFL, libFuzzer)
* Kompilovat s ochranami (stack canaries, ASan)



#### **2. Use-After-Free / Double-Free (CWE-416, CWE-415)**



**Popis:** Použití nebo opětovné uvolnění paměti po jejím uvolnění.
**Jak identifikovat:**

* Použití raw pointeru po `delete`/`free()`
* Dva `shared\\\\\\\_ptr` odkazující na stejný objekt s nesprávnou správou refcountu
**Jak vyřešit:**
* Používat smart pointery (`std::unique\\\\\\\_ptr`, `std::shared\\\\\\\_ptr`) namísto raw pointerů
* Nastavit pointer na `nullptr` po uvolnění
* Používat AddressSanitizer pro detekci za běhu



#### **3. Integer Overflow/Underflow (CWE-190)**



**Popis:** Přetečení celočíselné proměnné vede k nesprávnému výpočtu velikosti/indexu.
**Jak identifikovat:**

* Výpočet velikosti bufferu z uživatelského vstupu bez kontroly rozsahu
* Signed integer overflow (nedefinované chování dle C++ standardu)
**Jak vyřešit:**
* Validovat rozsah vstupních hodnot před aritmetickými operacemi
* Používat bezpečné typy (`size\\\\\\\_t` s kontrolou), knihovny jako SafeInt



#### **4. Out-of-Bounds Read (CWE-125)**



**Popis:** Čtení dat mimo hranice bufferu.
**Jak identifikovat:**

* Iterace za hranicí pole/vektoru
* Nesprávný výpočet délky při kopírování paměti
**Jak vyřešit:**
* Používat `.at()` namísto `\\\\\\\[]` u `std::vector` pro kontrolu hranic
* Používat AddressSanitizer/Valgrind pro detekci



#### **5. NULL Pointer Dereference (CWE-476)**



**Popis:** Přístup k hodnotě přes nulový pointer.
**Jak identifikovat:**

* Chybějící kontrola návratové hodnoty `malloc()`/`new` před použitím
* Volání metody na pointeru bez ověření, že není `nullptr`
**Jak vyřešit:**
* Vždy ověřit pointer před dereferencí
* Používat referencí namísto pointerů, kde je to možné



#### **6. Uninitialized Variable Usage (CWE-908)**



**Popis:** Použití proměnné/paměti bez předchozí inicializace.
**Jak identifikovat:**

* Deklarace proměnné bez výchozí hodnoty a její následné použití
**Jak vyřešit:**
* Vždy inicializovat proměnné při deklaraci
* Používat statické analyzátory (Cppcheck, Clang Static Analyzer)



#### **7. Format String Vulnerability (CWE-134)**



**Popis:** Uživatelský vstup použit jako format string.
**Jak identifikovat:**

* `printf(userInput)` místo `printf("%s", userInput)`
**Jak vyřešit:**
* Nikdy nepoužívat uživatelský vstup přímo jako format string
* Používat statickou analýzu k odhalení chybějícího formátovacího řetězce



#### **8. Race Conditions / TOCTOU (CWE-362, CWE-367)**



**Popis:** Souběh vláken vede k nekonzistentnímu stavu.
**Jak identifikovat:**

* Přístup ke sdílené proměnné bez mutexu/atomické operace
* Kontrola existence souboru a jeho následné otevření v oddělených krocích (`access()` + `open()`)
**Jak vyřešit:**
* Používat mutexy/`std::atomic` pro sdílená data
* Používat atomické systémové operace namísto kontrola-pak-akce



#### **9. Command Injection (CWE-78)**



**Popis:** Spuštění shell příkazu s nesanitizovaným vstupem.
**Jak identifikovat:**

* `system()`, `popen()` s konkatenovaným uživatelským vstupem
**Jak vyřešit:**
* Vyhnout se `system()`, používat `execve()` s explicitními argumenty
* Validovat/escapovat vstup



#### **10. Resource Leak – File Descriptors/Memory (CWE-775, CWE-401)**



**Popis:** Neuvolněné prostředky (paměť, file handle).
**Jak identifikovat:**

* Chybějící `delete`/`free()` po `new`/`malloc()`
* Otevřený `FILE\\\\\\\*`/file descriptor bez `fclose()`/`close()`
**Jak vyřešit:**
* Používat RAII vzory (smart pointery, `std::fstream`)
* Nástroje jako Valgrind pro detekci memory leaků











## **SQL (napříč jazyky)**



#### **1. Klasická SQL Injection (CWE-89)**



**Popis:** Vložení SQL příkazů přes nesanitizovaný vstup.
**Jak identifikovat:**

* Konkatenace uživatelského vstupu do SQL řetězce v jakémkoliv jazyce
* Chybějící prepared statements/parametrizace
* WAF/DB logy obsahující `UNION SELECT`, `OR 1=1`, `--`
**Jak vyřešit:**
* Vždy používat parametrizované dotazy/prepared statements
* Používat ORM namísto raw SQL, kde je to možné
* Nastavit least privilege pro databázového uživatele (bez DROP/CREATE práv)



#### **2. Blind SQL Injection**



**Popis:** Injection bez přímé viditelnosti výstupu, založená na časování/booleovské odezvě.
**Jak identifikovat:**

* Aplikace nevrací chybové zprávy, ale chování se liší podle vstupu (`AND 1=1` vs `AND 1=2`)
**Jak vyřešit:**
* Stejná obrana jako u klasické SQL injection – parametrizace, whitelisting vstupu



#### **3. Second-Order SQL Injection**



**Popis:** Škodlivý vstup je uložen a použit v dotazu později, ne okamžitě.
**Jak identifikovat:**

* Vstup validovaný při vstupu, ale znovu použitý v SQL dotazu bez opětovné sanitizace
**Jak vyřešit:**
* Sanitizovat/parametrizovat při každém použití dat v dotazu, ne jen při prvním vstupu



#### **4. SQL Injection přes ORM (CWE-564)**



**Popis:** Nesprávné použití ORM umožňující injection (např. raw query metody).
**Jak identifikovat:**

* Použití `.raw()`, `.extra()` metod ORM s uživatelským vstupem bez parametrizace
**Jak vyřešit:**
* Vyhnout se raw metodám ORM s nedůvěryhodným vstupem
* Pokud nutné, použít parametrizované varianty raw dotazů



#### **5. Nadměrná oprávnění databázového účtu**



**Popis:** Aplikace používá DB účet s právy, které nepotřebuje.
**Jak identifikovat:**

* DB uživatel aplikace má práva DROP/CREATE/GRANT
**Jak vyřešit:**
* Nastavit least privilege – aplikační účet pouze se SELECT/INSERT/UPDATE právy potřebnými pro danou funkci



#### **6. Information Disclosure přes chybové zprávy**



**Popis:** SQL chybové zprávy odhalují strukturu databáze.
**Jak identifikovat:**

* Detailní SQL error text vrácený přímo uživateli/klientovi
**Jak vyřešit:**
* Zachytávat SQL výjimky a vracet obecnou chybovou zprávu
* Logovat detail chyby pouze na serveru











## **Zdroje pro rozšíření databáze**

Tato databáze vychází z OWASP Top 10 (2025), CWE Top 25 Most Dangerous Software Weaknesses a specifických analýz zranitelností pro jednotlivé jazyky. Doporučuje se pravidelně databázi aktualizovat podle nových vydání OWASP Top 10 a CWE Top 25, protože se pořadí a kategorie v čase mění.

