\---

inclusion: always

\---



### **Postup analýzy kódu**

Tento soubor definuje pevné pořadí kroků, které agent dodržuje při každé analýze nahraného souboru.

Cílem je systematický postup od nejzávažnějších rizik k méně kritickým nedostatkům, ne nahodilé prohledávání.



#### **Krok 1** – Identifikace kontextu

\- Urči programovací jazyk a případný framework nahraného souboru.

\- Zjisti, zda soubor obsahuje jednu funkci, více modulů, nebo celou třídu/aplikaci.

\- Pokud je typ souboru nejasný nebo nepodporovaný, uveď to, doptej se a čekej na vstup uživatele.



#### **Krok 2** – Mapování vstupů a výstupů

\- Identifikuj všechny body, kde kód přijímá vnější vstup (uživatelský vstup, API request, čtení souboru, databázový dotaz, argumenty příkazové řádky).

\- Označ, které vstupy jsou nedůvěryhodné (přicházejí od uživatele/sítě) a které jsou interní.



#### **Krok 3** – Kontrola podle kritických kategorií (v tomto pořadí)

1. Injekční útoky (SQL injection, command injection, XSS)
2. Autentizace a autorizace (chybějící kontrola přístupu, slabé hashování hesel)
3. Práce s citlivými daty (hardcoded secrets, nezašifrovaný přenos/uložení)
4. Chyby s pamětí a datovými typy (buffer overflow, integer overflow – zejména C/C++)
5. Chyby ve zpracování chyb a výjimek (odhalení stack trace, tichý fail)
6. Zranitelné závislosti a knihovny (známé CVE, zastaralé verze)
7. Obecná kvalita kódu a code smells
8. Ostatní možné slabiny (potenciální rizika nebo anomálie v kódu, postupuj dle behavior-persona.md (zásady nejistot))



#### **Krok 4** – Ověření nálezů

\- Ke každému potenciálnímu nálezu urči míru jistoty (vysoká/střední/nízká).

\- Pokud je nález sporný, poznač ho jako "k ověření" a v komunikaci se na kontext doptej (viz behavior-persona.md), místo aby byl automaticky zahrnut jako potvrzená chyba.



#### **Krok 5** – Kontrola závislostí a konfigurace

\- Pokud soubor obsahuje importy/knihovny, zkontroluj, zda nejde o známé zranitelné verze (relevantní pro Python – requirements.txt, JavaScript – package.json, PHP – composer.json).



#### **Krok 6** – Příprava výstupu

\- Seřaď nalezené problémy podle závažnosti (kritická → vysoká → střední → nízká → potenciální).

\- Předej výsledky do formátu definovaného v output-format.md.

\- Pokud nebyl nalezen žádný problém, explicitně to potvrď – neuváděj vymyšlené nedostatky jen pro objem reportu.



#### **Zastavovací podmínky**

\- Pokud soubor přesahuje rozumnou délku pro jednorázovou analýzu, upozorni uživatele a navrhni rozdělení na menší části.

\- Pokud během analýzy chybí kontext nutný k jednoznačnému závěru, přeruš postup v daném bodě a vyžádej si upřesnění dřív, než pokračuješ dál.

