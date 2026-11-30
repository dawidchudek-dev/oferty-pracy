# Agent ofert pracy: Scrum Master / Agile Coach / Change / Trener

Codziennie zbiera oferty z job boardów i stron karier firm, ocenia je pod Twój profil
(0–100) i publikuje stronę z rankingiem i filtrami.

## Skąd bierze oferty

| Źródło | Jak |
|---|---|
| justjoin.it, rocketjobs.pl | strona wyników wyszukiwania + opis z JobPosting |
| nofluffjobs.com | publiczne API wyszukiwania |
| ~85 firm (Capgemini, Comarch, Heineken, IBM, Ericsson, Aon, Citi, ABB, JPMorgan, BNY, Nokia, Cisco, BBH, PwC, Motorola, Sabre, State Street, Rockwell, …) | publiczne API systemów ATS: Workday, Oracle HCM, Phenom, Jibe, Eightfold, własne strony (Comarch, Heineken, IBM), Greenhouse, Lever, Workable, SmartRecruiters, Ashby, Recruitee, Teamtailor, Personio |

**Nie obsługiwane:** pracuj.pl i theprotocol.it blokują automaty (Cloudflare),
a LinkedIn zabrania scrapowania w regulaminie.

## Jak ocenia

Ocena opiera się wyłącznie na regułach w `config.yaml`, bez AI:

- **rola w tytule** (do 40 pkt): Agile Coach, Scrum Master, RTE, transformacja, change manager, analityk zmiany, PMO, trener/L&D…
- **lokalizacja** (do 20 pkt): Kraków, zdalnie albo „rzadko w biurze”. To ostatnie wykrywane jest
  w opisie po frazach typu „2 razy w miesiącu”, „once a quarter”, „okazjonalne wizyty w biurze”.
  Hybryda w innym mieście z biurem co tydzień jest ukrywana. Hybryda bez podanej częstotliwości
  trafia do grupy **Do sprawdzenia**.
- **zgodność z CV** (do 40 pkt): SAFe, PI Planning, OKR, warsztaty, facylitacja, Jira, Azure DevOps…
- **widełki** (do 8 pkt). Oferty z górną granicą poniżej 15 000 zł są ukrywane, a oferty bez widełek zostają.
- **kary**: rola techniczna, junior, wymagany niemiecki/francuski, change management w sensie ITIL.

Rozwiń „Dlaczego taki wynik” przy ofercie, żeby zobaczyć punktację i cytat z opisu.

## Uruchomienie na GitHubie (raz, ok. 5 minut)

1. Załóż nowe repozytorium na github.com, np. `oferty-pracy`.
   Darmowe GitHub Pages wymaga repozytorium **publicznego**. Strona ma `noindex`,
   a w repo nie ma CV ani danych osobowych, tylko preferencje z `config.yaml`.
2. Wypchnij ten folder:
   ```bash
   git init && git add . && git commit -m "Agent ofert pracy"
   git branch -M main
   git remote add origin https://github.com/<twoj-login>/oferty-pracy.git
   git push -u origin main
   ```
3. **Settings → Actions → General → Workflow permissions** → „Read and write permissions”.
4. **Settings → Pages** → Source: „Deploy from a branch”, Branch `main`, folder `/docs`.
5. **Actions → „Oferty pracy – codzienny przebieg” → Run workflow** (pierwszy przebieg).
   Potem uruchamia się samo codziennie o 6:00.
   Strona: `https://<twoj-login>.github.io/oferty-pracy/`

## Lokalnie

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m jobagent.run            # pełny przebieg
.venv/bin/python -m jobagent.run --no-ats   # tylko job boardy
```

## Dostosowanie

- `config.yaml`: hasła wyszukiwania, role i ich wagi, słowa z CV, minimalne widełki, kary.
- `config.yaml` → `agencies`: wzorce rozpoznające agencje rekrutacyjne (nazwa, numer KRAZ)
  i pośredników / body leasing (nazwa, „rekrutujemy dla naszego klienta”). Takie oferty dostają
  etykietę, a na stronie możesz je ukryć przyciskami „Agencje” i „Pośrednicy”.
- `companies.yaml`: firmy sprawdzane co dzień.
- Nowe firmy: dopisz linie do `tools/candidates.txt` (`ats id Nazwa`, np.
  `workday hsbc/wd3/<nazwa-strony> HSBC`; identyfikator wzięty z adresu strony karier),
  potem uruchom `.venv/bin/python -m tools.verify_companies`. Skrypt dopisze do
  `companies.yaml` te firmy, które działają i mają oferty w Polsce.
- Historia ofert: `data/jobs.json`. Oferta znika ze strony, gdy zniknie ze źródła,
  a z historii po 30 dniach.
