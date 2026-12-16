# Jedlý podiel suroviny

Stav — používateľ schválil rozhodnutia 1A až 5A.

## Potreba výživovej poradkyne

Pri nákupe celého kurčaťa sa do rizota použije iba mäso. Podobne vzniká
odpad pri ovocí, zelenine a vajciach. Poradkyňa chce zadať podiel, ktorý
sa má započítať do výživy. Pri surovinách vybratých pred podávaním chce
vedome vynechať ich príspevok aj upozornenie na chýbajúcu hmotnosť kusu.

## Schválené rozhodnutia

- Podiel v celých percentách od 0 do 100 % sa zadáva na karte tovaru. Riadok receptu môže mať
  vlastnú hodnotu vrátane výslovnej nuly.
- Zmena na karte ovplyvní všetky recepty bez vlastnej hodnoty aj výpočty
  už uložených jedálničkov. Výnimka v recepte má prednosť.
- Pri 0 % sa riadok vynechá z výživy aj z hlásenia o chýbajúcej hmotnosti.
  Ostatné neúplné riadky majú zostať viditeľné.
- Sklad a cena vždy pracujú s celým množstvom.

## Príklady

- Pri 2 kg kurčaťa a ilustračnom podiele 60 % sa výživa vypočíta
  z 1,2 kg. Cena a sklad vychádzajú z 2 kg.
- Bobkový list zadaný v kusoch bez hmotnosti pri 0 % nevyvolá upozornenie.
  Iná surovina v kusoch bez hmotnosti pri 100 % ho naďalej vyvolá.
- Ak je na karte 80 % a v recepte 0 %, zmena karty na 90 % zachová
  v tomto recepte nulu. Recept bez výnimky použije 90 %.

## Predvolené hodnoty a oprávnenia

- Predvolená hodnota 100 % pre nové aj existujúce karty zachová dnešné výpočty.
- Výživové údaje na karte sa vzťahujú na jedlú časť. Množstvo v recepte
  vyjadruje množstvo pred očistením. Ak už je uvedená čistá hmotnosť,
  v recepte sa použije 100 %, aby sa odpad neodpočítal dvakrát.
- Na karte mení podiel výživová poradkyňa, v recepte aj kuchár. Správca môže oboje.

## Prenos údajov

Skladový import ani export XLSX nezahŕňa jedlý podiel. Kompletná záloha zachová podiel na karte aj výnimku v recepte.

## Rozhodnutia po kontrole

- 7A — administrátorský XLSX surovín receptu prenáša aj vlastný podiel riadku vrátane nuly. Prázdna bunka znamená dedenie z karty.
- 8A — pri názve suroviny zobrazíme zdedené percento pod 100 % alebo každú výslovnú výnimku. Zdedených 100 % zostane bez štítka.
