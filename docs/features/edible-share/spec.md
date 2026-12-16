# Jedlý podiel suroviny

Podľa [schváleného zámeru](intent.md). Po kontrole návrhu používateľ zvolil celé percentá a schválil ostatné časti vrátane pravidiel pre XLSX.

## Používateľské rozhranie

- Karta tovaru v časti výživa — povinné pole „Jedlý podíl (%)“ s hodnotou 100 pri vytvorení. Pomocný text vysvetlí, že údaje sú na 100 g alebo 100 ml jedlej časti.
- Pridanie a úprava suroviny — v RecipeArticleForm pridať voliteľné pole „Jedlý podíl v receptu (%)“. Po výbere zobraziť hodnotu z karty vedľa poľa. Nevkladať ju do vstupu. Prázdne pole preberá zmeny z karty. Vymazaním výnimky sa obnoví preberanie.
- Pri 0 % zobraziť „Nezapočítává se do výživy“. Pri už očistenej hmotnosti odporučiť 100 %. Pri zmene vybraného tovaru aktualizovať nápovedu. Výpočet musí fungovať aj bez JavaScriptu.
- Pripraviť české a anglické texty vrátane oboch changelogov.

## Dáta a výpočet

V kicoma/kitchen/models.py pridať Article.edible_percent s predvolenou hodnotou 100 a RecipeArticle.edible_percent_override s NULL pre preberanie. Použiť PositiveSmallIntegerField, rozsah 0 až 100 vrátane, validátory aj databázové obmedzenia. V oboch formulároch použiť krok 1 a zobrazovať celé percentá (napr. 60 %). Zlomkové percentá odmietnuť bez zaokrúhľovania. Pri generovaní migrácie zahrnúť HistoricalArticle. Staré záznamy dostanú 100 a riadky NULL. Históriu pred zavedením poľa interpretovať ako pôvodné výpočty so 100 %.

V RecipeArticle.nutrition_factor vybrať výnimku cez explicitný test na None. Pri nule vrátiť Decimal("0") ešte pred kontrolou hmotnosti kusu. Pri kladnom podiele zachovať dnešné prevody aj None pre kus bez hmotnosti. Inak vynásobiť pôvodný faktor podielom deleným 100 bez priebežného zaokrúhlenia. Podiel nepatrí do NUTRITION_FIELDS. Súhrny receptov a jedálničkov používajú tento faktor len raz.

Pri nulovom podiele na karte nevyžadovať hmotnosť kusu len kvôli vyplneným živinám. Naďalej validovať dvojicu hmotnosť a jednotka, ak je niektorá zadaná. Kladná výnimka bez hmotnosti obnoví varovanie v recepte. Nezmeniť správanie prázdnych živín, alergény, množstvo, cenu ani skladové pohyby.

## Oprávnenia a prenos dát

V ArticleForm povoliť nové pole poradkyni a správcovi. Skladník bez ďalšej roly nesmie prepísať hodnotu ani podvrhnutým POST. Zachovať prístup superpoužívateľa. Existujúce RecipeArticleCreateView a RecipeArticleUpdateView povoľujú kuchára aj poradkyňu. Overiť aj správcu.

Skladový XLSX používa ArticleResource, ktorý automaticky zahŕňa modelové polia. Vylúčiť nový podiel zo skladového importu aj exportu. Pri importe ponechať existujúcu hodnotu alebo 100 pre nový tovar. Skontrolovať aj administrátorské importy a oprávnenia. Plná záloha musí preniesť obe polia vrátane rozdielu medzi NULL a nulou.

## Akceptačné testy

| Vstup a akcia | Očakávanie | Overenie |
| --- | --- | --- |
| 2 kg, 60 %, 10 g bielkovín na 100 g, 4 porcie | 120 g spolu, 30 g na porciu, cena a sklad ako pri 2 kg | model a jedálniček |
| 500 ml pri 50 %, 2 kusy po 50 g pri 75 % | faktory 2,5 a 0,75 | model |
| Dve kusové suroviny bez hmotnosti, jedna má 0 % | varovanie iba pri druhej, aj v jedálničku | pohľady |
| Karta 0 %, výnimka 100 %, chýba hmotnosť kusu | varovanie sa zobrazí | model a formulár |
| Karta 80 → 90 %, riadky bez výnimky, s 0 a 100 % | 90, 0 a 100 % aj v starom jedálničku. Po vymazaní výnimky 90 % | integračný test |
| 0, 62 a 100 oproti −1, 101 a 62,5 | prvé tri hodnoty prejdú, ostatné formulár odmietne | formuláre a lokalizácia |
| Kuchár, poradkyňa, skladník, správca a superpoužívateľ | kontrola čítania a zápisu podľa rolí vrátane POST a XLSX | pohľady a import |
| Migrácia pôvodných dát, obnova starej a novej zálohy | pôvodné výsledky zachované, nové výnimky sa obnovia | dočasná SQLite |
| Výber tovaru, uloženie nuly a vymazanie výnimky | správna nápoveda a výsledky po načítaní | prehliadač v češtine a angličtine |

## Postup implementácie

1. Pripraviť testy výpočtov, modely a migráciu. Overiť na syntetických dátach.
2. Doplniť formuláre, prístupové kontroly, importy, texty a testy pohľadov.
3. Spustiť bash verify.sh z koreňa projektu, prejsť oba jazyky a zaznamenať výsledky.
4. Pred nasadením overiť obnoviteľnú zálohu každej dotknutej inštancie. Pri návrate zachovať nové hodnoty exportom pred odstránením stĺpcov. Nasadenie vyžaduje samostatný súhlas.

## Doplnenie po kontrole (7A a 8A)

RecipeArticleResource prenáša edible_percent_override ako celé číslo 0 až 100.
Prázdna bunka obnoví dedenie. Ak stĺpec v staršom súbore chýba, aktualizácia
ponechá hodnotu nezmenenú. Pri prenose medzi inštanciami závisí zdedený
podiel od karty v cieľovej inštancii. Import vyžaduje oprávnenie na import
v administrácii a rolu na úpravu surovín receptu. Skladový XLSX zostáva bez podielu.

RecipeArticleTable pridá k názvu štítok pri každej výnimke (aj 100 %)
a pri zdedenom podiele pod 100 %. Súhrnný riadok zostane bez štítka.
