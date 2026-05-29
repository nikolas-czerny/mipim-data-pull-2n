 # MIPIM Export Script

Tento skript stáhne kontakty z MIPIM Participant Directory a uloží je do Excel souboru.

Výstup obsahuje hlavní pole:

- jméno
- e-mail
- telefon
- firma
- země
- company activity

Výsledný soubor se uloží jako:

```text
mipim_export.xlsx
```

## Požadavky
```text
Python 3.11+
```

# Jak spustit?
## První nastavení
1. Rozbalte ZIP se skriptem
2. Zkopírujte soubor
```text
.env.example
```
3. Kopii přejmenujte na:
```text
.env
```
4. Spusťte
```text
setup.bat
```

## Spuštění exportu
Po dokončení setupu spusťte
```text
run.bat
```
Upozornění - může se otevřít chrome okno s formulářem pro přihlášení (kvůli 1. spuštění nebo vypršení platnosti tokenu)

Pokud takhle nastane, udělejte:
1. Přihlaste se
2. Přijměte cookies po přihlášení
3. Pokud by náhodou nastalo že kód nedostane klíč - musíte jít na sekci "Participants"

## Možné nastavení
V souboru .env lze upravit
```text
MIPIM_MAX_PAGES=0
```
Pokud je nastaven na 0, stáhne všechny data. Pro test je lepší nastavit třeba na hodnotu 3

# Výstupy
Po dokončení vzniknou tyhle soubory:
```text
mipim_export.xlsx
mipim_all_participants.csv
mipim_participants_raw.json
```

Hlavní soubor pro použití
```text
mipim_export.xlsx
```
Excel tabulka s několikati sheety

# Poznámka
Soubor .env neposílejte ani nikam věřejně nenahrávejte. Může obsahovat přístupový klíč.