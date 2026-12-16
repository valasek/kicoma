# Kontrola jedlého podielu 16. 12. 2026

## Prehliadač

Automatizovaná kontrola cez Playwright a Chrome na lokálnom Django serveri
s dočasnou SQLite, syntetickými údajmi a prihláseným kuchárom. České a anglické
rozhranie používali tú istú testovaciu databázu. Externé požiadavky boli blokované.
Postup možno zopakovať ručne na stránke úpravy suroviny.

| Krok | Očakávaný výsledok | CS | EN |
| --- | --- | --- | --- |
| Otvoriť riadok s 2 kg tovaru a kartou 60 % | Prázdna výnimka, nápoveda 60 % | OK | OK |
| Vybrať tovar so 100 % a vrátiť pôvodný | Nápoveda sa aktualizuje | OK | OK |
| Zadať 0 a uložiť | Oznam o vynechaní z výživy, presmerovanie na recept | OK | OK |
| Znova otvoriť riadok | Výnimka 0 aj oznam zostali | OK | OK |
| Zmeniť vybraný tovar pri zadanej nule | Viditeľné upozornenie na kontrolu podielu | OK | OK |
| Vrátiť pôvodný tovar, vymazať výnimku a uložiť | Po otvorení prázdne pole, 60 %, bez oznamu. V DB NULL, faktor 12 | OK | OK |

## Závery po kontrole

- Pri úprave bez JavaScriptu server zobrazí hodnotu karty pri prvom načítaní. Zmena výberu aktualizuje nápovedu cez JavaScript.
- Chybný podiel sám nevyvolá chyby chýbajúcej hmotnosti. Neúplná dvojica hmotnosť a jednotka zostáva chybou.
- 7A a 8A boli schválené. Testy v kicoma/kitchen/test_edible_share.py overujú prenos cez XLSX vrátane starého súboru, oprávnenia a štítky pri názve suroviny. Skladový XLSX zostáva bez podielu.
- Nasadenie ani obnova zákazníckych databáz neboli súčasťou kontroly.

## Používateľská akceptácia

Vlastník projektu schválil funkciu jedlého podielu v lokálnom deme na ukážkovom recepte „Rizoto – jedlý podíl“ bez pripomienok. Nasadenie vyžaduje samostatný súhlas.
