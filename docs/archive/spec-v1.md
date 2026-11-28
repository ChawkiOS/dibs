# 💸 Le chasseur d'argent oublié — Europe & États-Unis

> Un agent qui fouille tes emails (et plus tard tes relevés bancaires) pour trouver l'argent qu'on te doit sans que tu le saches, estime combien c'est, et prépare la réclamation prête à envoyer, dans le bon pays, la bonne langue et la bonne devise.

Document de cadrage pour un développement avec Claude Code.
Rédigé le 28 novembre 2026. **Les règles juridiques et les barèmes doivent être revérifiés avant mise en production** (voir § 12).

---

## 1. Le problème

Partout, les gens laissent filer de l'argent auquel ils ont droit :

- 🇫🇷 Un TGV en retard de 45 min → personne ne demande la G30.
- 🇬🇧 Un train britannique en retard de 20 min → Delay Repay jamais réclamé (environ 100 M£ non réclamés par an selon Transport Focus).
- 🇪🇺 Un vol Madrid → Berlin retardé de 3 h 20 → 400 € jamais réclamés.
- 🇺🇸 Un vol intérieur américain annulé → remboursement en cash dû, mais la compagnie a donné un avoir.
- 🇺🇸 Tu as acheté un produit visé par un *class action settlement* → tu ne l'as jamais su.
- 🌍 Un colis jamais arrivé, un abonnement résilié encore prélevé, un remboursement promis jamais reçu.

Pourquoi personne ne réclame :
1. **On ne sait pas** qu'on y a droit (et les règles changent d'un pays à l'autre).
2. **On oublie** (les délais passent).
3. **C'est pénible** (trouver le billet, la référence, le bon formulaire, écrire dans la bonne langue).

L'agent supprime ces trois freins : il **détecte**, il **se souvient des délais**, il **prépare tout**.

**Ce qui existe déjà** : chaque service couvre *un seul* cas, souvent avec une commission (AirHelp/Flightright pour les vols européens, 25-35 %), ou demande de remplir un questionnaire à la main (sites de *class actions*). **Ici : tous les cas, plusieurs pays, détectés automatiquement à partir de tes propres emails, sans commission.**

---

## 2. Principe multi-pays

### 2.1 L'idée clé : des « packs de règles » par juridiction

Le moteur ne connaît aucun pays en dur. Chaque juridiction est un dossier de règles YAML :

```
rules/
├── eu/          # règles valables dans toute l'UE (vols 261, rail 2021/782, conso)
├── fr/          # spécificités France (SNCF G30, caution logement…)
├── de/          # Deutsche Bahn…
├── uk/          # UK261, Delay Repay, Consumer Rights Act
├── us/          # DOT refunds, chargebacks, class actions, unclaimed property
└── _template/   # pour ajouter un pays
```

**Ajouter un pays = ajouter des fichiers YAML et des templates**, sans toucher au code.

### 2.2 Quelle règle s'applique ? (résolution)

Pour chaque dossier, le moteur détermine la juridiction à partir des **faits** et non du pays de l'utilisateur :

| Cas | Ce qui décide |
|-----|---------------|
| Vol | Aéroport de départ, aéroport d'arrivée, nationalité de la compagnie |
| Train | Opérateur + pays du trajet |
| Achat en ligne | Pays du marchand + pays de résidence de l'utilisateur |
| Chargeback / unclaimed property / class action | Pays (et État US) de résidence de l'utilisateur, émetteur de la carte |

Un même événement peut relever de **plusieurs régimes** : le moteur les évalue tous et propose le plus avantageux (ex. G30 SNCF plus généreuse que le minimum européen).

### 2.3 Profil utilisateur (au premier lancement)

```yaml
residence_country: FR          # FR, DE, ES, IT, UK, US…
residence_state: null          # obligatoire si US (ex. CA, NY) : unclaimed property, lois d'État
languages: [fr, en]            # langues des réclamations
currency: EUR
cards:                         # pour chargebacks / protections (V2)
  - { issuer: "Chase", network: "Visa", country: US }
```

---

## 3. Périmètre fonctionnel

### 3.1 Catalogue des créances

Légende : ✅ MVP · 🔜 V2 · 🔭 V3

#### ✈️ Aérien

| Juridiction | Règle | Ce qui est dû (à vérifier) | Étape |
|-------------|-------|----------------------------|-------|
| 🇪🇺 UE (+ Islande, Norvège, Suisse) | Règl. CE 261/2004 | **Indemnisation forfaitaire** 250 / 400 / 600 € selon la distance si arrivée ≥ 3 h de retard, annulation tardive ou refus d'embarquement (sauf circonstances extraordinaires). Montants et seuil maintenus par la réforme de 2026, application prévue au plus tôt fin 2027 | ✅ |
| 🇬🇧 Royaume-Uni | UK261 (version britannique du 261) | Mêmes principes, montants en £ (≈ 220 / 350 / 520 £) | ✅ |
| 🇺🇸 États-Unis | Règle DOT sur les remboursements automatiques | **Pas d'indemnisation pour retard** (le projet de règle a été retiré). En revanche : **remboursement en cash** si vol annulé ou « changement significatif » (> 3 h en domestique, > 6 h en international) et que tu n'as pas voyagé ; remboursement des **frais de bagage** si bagage livré en retard (12 h domestique, 15-30 h international) | ✅ |
| 🇺🇸 États-Unis | Refus d'embarquement involontaire (surbooking) | Indemnisation selon la durée du retard et le prix du billet | 🔜 |
| 🇨🇦 Canada (bonus) | APPR | Indemnisation selon la taille de la compagnie et le retard | 🔭 |

**Point clé US** : les compagnies proposent souvent un **avoir** (*travel credit*) au lieu du cash. L'agent détecte « vol annulé + avoir émis + pas de nouveau vol pris », donc remboursement en cash réclamable.

#### 🚆 Ferroviaire

| Juridiction | Règle | Ce qui est dû (à vérifier) | Étape |
|-------------|-------|----------------------------|-------|
| 🇪🇺 Défaut UE | Règl. UE 2021/782 | 25 % du billet de 60 à 119 min de retard, 50 % à partir de 120 min | ✅ |
| 🇫🇷 SNCF TGV INOUI / Intercités | Garantie G30 | 25 % (30 min–2 h), 50 % (2–3 h), 75 % (> 3 h, national) ; bon d'achat entre 30 min et 1 h | ✅ |
| 🇫🇷 Ouigo | Minimum UE | 25 % / 50 % | ✅ |
| 🇩🇪 Deutsche Bahn | Fahrgastrechte | 25 % dès 60 min, 50 % dès 120 min ; forfaits pour abonnements / BahnCard 100 ; seuil minimal de 4 € | ✅ |
| 🇬🇧 Royaume-Uni | Delay Repay (DR15 / DR30 selon l'opérateur) | Dès 15 ou 30 min selon l'opérateur ; ex. DR15 : 25 % du billet simple (15-29 min), 50 % (30-59 min), 100 % (60-119 min) | ✅ |
| 🇪🇸 Renfe, 🇮🇹 Trenitalia, Eurostar… | Politiques propres, sinon minimum UE | Variable | 🔜 |
| 🇺🇸 Amtrak | Pas de régime légal d'indemnisation | Remboursement si annulation ; gestes commerciaux au cas par cas | 🔜 |

#### 🛒 Consommation

| Juridiction | Cas | Ce qui est dû (à vérifier) | Étape |
|-------------|-----|----------------------------|-------|
| 🌍 Partout | **Colis non livré / abîmé** | Remboursement ou nouvel envoi (UE : le vendeur est responsable jusqu'à la livraison) | ✅ |
| 🌍 Partout | **Remboursement promis jamais reçu** | Le montant promis | ✅ |
| 🌍 Partout | **Abonnement résilié encore prélevé** | Remboursement des prélèvements indus | 🔜 |
| 🇪🇺 UE | Droit de rétractation | 14 jours pour un achat à distance | 🔜 |
| 🇪🇺 UE | Garantie légale de conformité | 2 ans minimum | 🔜 |
| 🇬🇧 UK | Consumer Rights Act 2015 | Droit de rejet de 30 jours, puis réparation / remplacement | 🔜 |
| 🇺🇸 US | **Chargeback carte de crédit** (Fair Credit Billing Act) | Contestation d'une erreur de facturation ou d'un service non fourni, dans les **60 jours** suivant le relevé | 🔜 |
| 🇺🇸 US | Garanties propres aux cartes (price protection, extended warranty) | Selon l'émetteur | 🔭 |
| 🌍 Partout | Baisse de prix après achat | Selon la politique du marchand (aucune obligation légale en général) | 🔭 |

#### 🇺🇸 Spécial États-Unis : les deux gros gisements

| Cas | Comment l'agent aide | Étape |
|-----|----------------------|-------|
| **Class action settlements** | Il croise tes achats et tes comptes (trouvés dans tes emails : produits achetés, services utilisés, emails « notification of data breach ») avec une base de *settlements* ouverts. Il affiche la date limite et le lien vers le formulaire **officiel de l'administrateur**. C'est la grosse différence avec les sites existants, qui demandent de déclarer ses achats à la main | 🔜 (fort potentiel) |
| **Unclaimed property** (argent oublié détenu par les États : comptes dormants, chèques non encaissés, cautions…) | Recherche sur MissingMoney.com / sites des États : **faite par l'utilisateur** (formulaires et CAPTCHA). L'agent lui prépare la liste des noms, anciennes adresses et États à chercher, à partir de ses emails (déménagements, anciens employeurs), plus un rappel annuel | 🔜 |

**Alerte arnaques** : l'agent signale aussi les faux emails de « settlement » ou de « unclaimed money » qui demandent des frais ou des coordonnées bancaires.

#### 🏠 Logement et divers

| Juridiction | Cas | Étape |
|-------------|-----|-------|
| 🇫🇷 France | Caution logement : restitution sous 1 mois (état des lieux conforme) ou 2 mois, majoration en cas de retard | 🔜 |
| 🇺🇸 US | Security deposit : délais et pénalités **par État** | 🔭 |
| 🌍 Partout | Caution location voiture / matériel non restituée | 🔜 |
| 🌍 Partout | Doubles prélèvements, mutuelle / assurance santé, erreurs de facturation (relevés bancaires) | 🔭 |

### 3.2 Ce que l'agent fait pour chaque créance

1. **Détection** : il repère le cas et rassemble les emails qui le prouvent.
2. **Juridiction** : il détermine le ou les régimes applicables (§ 2.2).
3. **Qualification** : il vérifie les conditions (durée du retard, distance, délai écoulé…).
4. **Estimation** : montant probable **dans la devise d'origine** (€, £, $) plus un indice de confiance.
5. **Échéance** : date limite pour réclamer et nombre de jours restants.
6. **Préparation** : réclamation **dans la langue du destinataire**, avec les pièces à joindre et le lien vers le formulaire officiel.
7. **Suivi** : détecté → réclamé → en attente → payé / refusé → relance → escalade.

### 3.3 Ce que l'agent ne fait **jamais** seul

- ❌ Envoyer un email ou soumettre un formulaire sans validation explicite.
- ❌ Saisir des identifiants, un RIB/IBAN, un numéro de carte ou un SSN.
- ❌ Remplir un formulaire de *class action* (l'utilisateur atteste lui-même de son éligibilité : une fausse déclaration est illégale).
- ❌ Supprimer ou modifier un email.
- ❌ Suivre un lien de « settlement » ou d'« unclaimed money » venant d'un email non vérifié.

---

## 4. Expérience utilisateur

### 4.1 Parcours

```
1er lancement
   └─ Profil : pays (et État si US), langues, devise
   └─ Connexion Gmail (lecture seule)
   └─ Scan des 24 derniers mois
   └─ Rapport : « On t'a trouvé ~640 € + 85 $ dans 9 dossiers »

Ensuite (chaque semaine, automatiquement)
   └─ Scan des nouveaux emails + mise à jour des settlements ouverts (US)
   └─ Notification seulement s'il y a du nouveau ou une échéance proche
```

### 4.2 Le rapport (exemple)

```
💸 Argent récupérable : 640 € · 85 $ · 12 £   (confiance haute : 465 € · 85 $)

🔴 URGENT — échéance dans 9 jours
  • 🇪🇺 Vol IB3412 Madrid → Berlin, 14/09 — 3 h 40 de retard
    → 400 € (CE 261) · Brouillon EN prêt · [Voir] [Copier]

🟠 À faire
  • 🇫🇷 TGV 6123 Paris → Lyon, 02/11 — 52 min → 9,25 € (G30, bon d'achat)
  • 🇬🇧 Avanti West Coast London → Manchester, 18/10 — 22 min → 12 £ (DR15)
  • 🇺🇸 United UA1189 SFO → ORD annulé le 03/08, avoir de 85 $ émis, vol non pris
    → remboursement cash de 85 $ (règle DOT) · Brouillon EN prêt
  • 🇺🇸 Settlement « XYZ Data Breach » — tu as reçu une notification le 12/03
    → jusqu'à 50 $ · Date limite : 31/12 · [Formulaire officiel]

🟢 En attente de réponse
  • 🌍 Remboursement Zalando promis le 20/10 → 45 € — relance prévue le 05/12

✅ Récupéré cette année : 318 € · 40 $
```

### 4.3 Interfaces possibles (une seule pour le MVP)

| Option | Effort | Pour qui |
|--------|--------|----------|
| **A. CLI + rapport Markdown/HTML** | ⭐ | Valider le concept → **recommandé pour le MVP** |
| B. Skill Claude Code + connecteur Gmail MCP | ⭐ | Usage perso, zéro infra |
| C. App web (Next.js / FastAPI), multilingue | ⭐⭐⭐ | Ouvrir à d'autres utilisateurs |
| D. Rapport hebdo par email | ⭐⭐ | Version « set and forget » |

---

## 5. Architecture technique

### 5.1 Vue d'ensemble

```
┌──────────────┐   ┌──────────────┐   ┌───────────────┐   ┌────────────────┐
│  Collecteurs │ → │  Pré-filtre  │ → │  Extracteur   │ → │  Résolveur de  │
│  (Gmail API) │   │  multilingue │   │  LLM (Claude) │   │  juridiction   │
└──────────────┘   └──────────────┘   │  → JSON       │   └───────┬────────┘
                                      └───────────────┘           │
┌──────────────┐   ┌──────────────┐   ┌───────────────┐   ┌───────▼────────┐
│  Rapport /   │ ← │  Rédacteur   │ ← │  Base locale  │ ← │  Moteur de     │
│  Notification│   │  multilingue │   │  (SQLite)     │   │  règles (YAML) │
└──────────────┘   └──────────────┘   └───────────────┘   └────────────────┘
                                                                  ▲
                                         ┌────────────────────────┘
                                         │ Sources externes (V2) :
                                         │ settlements US, données de vol
```

**Principe : le LLM extrait, le code décide.**
- Claude lit les emails **dans n'importe quelle langue** (FR, EN, DE, ES, IT…) et en tire des faits structurés.
- Juridiction, éligibilité, montant et échéance sont **calculés en Python déterministe** à partir des règles versionnées. Pas de montant « halluciné ».

### 5.2 Stack

- **Langage** : Python 3.12
- **Emails** : Gmail API (scope `gmail.readonly`) via `google-api-python-client` ; Outlook / Microsoft Graph en V2 (très utilisé aux US)
- **LLM** : SDK `anthropic`, sortie JSON structurée (tool use / schéma)
- **Stockage** : SQLite
- **Règles** : YAML par juridiction dans `rules/`
- **Templates** : Jinja2, un dossier par langue dans `templates/`
- **Devises** : montants stockés dans la devise d'origine (`Decimal` + code ISO 4217) ; conversion pour l'affichage seulement
- **Fuseaux horaires** : tout en UTC en base, `zoneinfo` pour l'affichage (un retard se calcule en heure locale d'arrivée)
- **CLI** : `typer`
- **Tests** : `pytest` + emails anonymisés multilingues dans `tests/fixtures/`

### 5.3 Arborescence

```
chasseur-argent/
├── CLAUDE.md
├── README.md
├── pyproject.toml
├── .env.example
├── src/chasseur/
│   ├── cli.py
│   ├── profile.py               # pays, État US, langues, devise
│   ├── collectors/
│   │   ├── gmail.py
│   │   └── queries.py           # requêtes multilingues par catégorie
│   ├── prefilter.py
│   ├── extractors/
│   │   ├── base.py
│   │   ├── flight.py
│   │   ├── train.py
│   │   ├── order.py             # colis, remboursements, abonnements
│   │   └── settlement_signal.py # US : achats, notifications de fuite de données
│   ├── jurisdiction.py          # résolveur (§ 2.2)
│   ├── rules/
│   │   ├── engine.py
│   │   ├── loader.py            # charge rules/**/*.yaml, vérifie last_verified
│   │   └── geo.py               # distances haversine, pays des aéroports/gares
│   ├── sources/                 # V2
│   │   ├── settlements_us.py    # base de settlements ouverts
│   │   └── flight_status.py     # API de statut de vol
│   ├── claims/
│   │   ├── drafter.py
│   │   └── tracker.py
│   ├── money.py                 # Decimal + devise
│   ├── db.py
│   └── report.py
├── rules/
│   ├── eu/  { air_261_2004.yaml, rail_2021_782.yaml, consumer.yaml }
│   ├── fr/  { sncf_g30.yaml, ouigo.yaml, deposit_housing.yaml }
│   ├── de/  { db_fahrgastrechte.yaml }
│   ├── uk/  { uk261.yaml, delay_repay.yaml, consumer_rights_act.yaml }
│   ├── us/  { dot_refunds.yaml, dot_bag_fees.yaml, denied_boarding.yaml,
│   │          fcba_chargeback.yaml, unclaimed_property.yaml }
│   └── _template/rule.yaml
├── templates/
│   ├── fr/ en/ de/ es/ it/      # une réclamation par type et par langue
├── data/
│   ├── airports.csv             # IATA → pays, lat/lon (OurAirports, domaine public)
│   ├── airlines.csv             # code → pays du transporteur (UE ou non)
│   ├── rail_operators.yaml      # opérateur → pays, régime, lien formulaire
│   └── senders.yaml             # expéditeurs connus par catégorie et pays
└── tests/
    ├── fixtures/{fr,en,de,es}/
    └── test_*.py
```

---

## 6. Pipeline détaillé

### 6.1 Collecte : requêtes multilingues

```python
QUERIES = {
    "flight": (
        'subject:("boarding pass" OR "carte d\'embarquement" OR "Bordkarte" OR '
        '"tarjeta de embarque" OR "carta d\'imbarco" OR "itinerary" OR "flight" OR '
        '"vol" OR "Flug" OR "vuelo" OR "cancelled" OR "annulé" OR "storniert") newer_than:24m'
    ),
    "train": (
        'from:(sncf-connect.com OR ouigo.com OR bahn.de OR trainline OR renfe.com OR '
        'trenitalia.com OR eurostar.com OR amtrak.com OR avantiwestcoast.co.uk OR '
        'lner.co.uk OR gwr.com OR thameslinkrailway.com) newer_than:24m'
    ),
    "order": (
        '(subject:(order OR commande OR Bestellung OR pedido OR ordine OR shipped OR '
        'expédié OR versandt OR delivered OR livré)) newer_than:6m'
    ),
    "refund": (
        '(refund OR remboursement OR Erstattung OR reembolso OR rimborso OR '
        '"store credit" OR "travel credit" OR avoir OR Gutschein) newer_than:6m'
    ),
    "us_settlement_signal": (   # seulement si residence_country == US
        '("data breach" OR "notice of data" OR "security incident" OR '
        '"class action" OR "settlement") newer_than:36m'
    ),
}
```

- Ne stocker que : `message_id`, `thread_id`, date, expéditeur, sujet, langue détectée, corps texte nettoyé.
- **Cache** : ne jamais re-traiter un `message_id`.
- PDF joints (billets, factures) : extraction texte en V2.

### 6.2 Pré-filtre (sans LLM)

- Expéditeurs connus (`data/senders.yaml`).
- Regex : numéros de vol, codes IATA, montants (`€`, `£`, `$`, `EUR`, `USD`, `GBP`), numéros de commande.
- Objectif : environ 90 % d'emails en moins envoyés à Claude.

### 6.3 Extraction (Claude → JSON)

Un appel par **fil** (thread). Exemple de schéma pour un vol :

```json
{
  "is_relevant": true,
  "airline_code": "IB",
  "flight_number": "IB3412",
  "booking_reference": "X7K2LM",
  "origin_iata": "MAD",
  "destination_iata": "BER",
  "final_destination_iata": "BER",
  "single_booking": true,
  "scheduled_arrival_local": "2026-09-14T18:05:00",
  "actual_arrival_local": "2026-09-14T21:45:00 | null",
  "status": "on_time | delayed | cancelled | rescheduled | denied_boarding",
  "cancellation_notice_days": null,
  "passenger_travelled": true,
  "rebooking_accepted": false,
  "travel_credit_issued": { "amount": null, "currency": null },
  "ticket_price": { "amount": 189.00, "currency": "EUR" },
  "passengers": 1,
  "compensation_already_received": false,
  "reason_given_by_airline": "technical issue | weather | strike | ATC | null",
  "email_language": "en",
  "evidence_message_ids": ["18c2...", "18c3..."],
  "confidence": "high | medium | low"
}
```

Règles du prompt d'extraction :
- « N'invente aucune valeur ; absent = `null`. »
- « Garde la devise d'origine. Ne convertis jamais. »
- « Les heures sont en heure **locale** de l'aéroport ou de la gare. »
- « Cite les `message_id` qui prouvent chaque fait. »

### 6.4 Résolution de juridiction (exemples)

```python
def resolve_flight(f: FlightFacts) -> list[str]:
    regimes = []
    dep, arr = country(f.origin_iata), country(f.destination_iata)
    carrier = airline_country(f.airline_code)
    if dep in EU_261_AREA or (arr in EU_261_AREA and carrier in EU_261_AREA):
        regimes.append("eu/air_261_2004")
    if dep == "GB" or (arr == "GB" and carrier in UK_261_CARRIERS):
        regimes.append("uk/uk261")
    if dep == "US" or arr == "US":
        regimes.append("us/dot_refunds")       # remboursement, pas indemnisation
        regimes.append("us/dot_bag_fees")
    return regimes
```

> Les périmètres exacts (pays couverts, cas des compagnies non européennes, double couverture UE/UK) doivent être vérifiés et codés dans les YAML, pas dans le code.

### 6.5 Le point délicat : connaître le retard réel

1. **Email de l'opérateur** qui annonce le retard ou invite à réclamer (SNCF, DB et certains opérateurs britanniques le font ; Avanti propose même un Delay Repay automatique).
2. **Demander à l'utilisateur** : « Ton vol IB3412 est-il arrivé à l'heure ? [Oui] [Non, ~X h] [Je ne sais plus] ».
3. **V2** : API de statut de vol (FlightAware AeroAPI, AviationStack… payantes) ; données ouvertes ferroviaires quand elles existent (ex. données de régularité, Network Rail en UK).

### 6.6 Moteur de règles : format YAML commun

```yaml
id: uk/delay_repay
jurisdiction: UK
category: rail
label: Delay Repay (Great Britain)
source_urls:
  - https://www.gov.uk/government/publications/train-operating-companies-passengers-charter-compensation
last_verified: 2026-11-28
effective_from: null
effective_until: null
currency: GBP
applies_to:
  operator_scheme_from: data/rail_operators.yaml   # DR15 ou DR30 selon l'opérateur
variants:
  DR15:
    tiers:
      - { min_delay: 15,  max_delay: 29,  rate: 0.25, base: single_fare }
      - { min_delay: 30,  max_delay: 59,  rate: 0.50, base: single_fare }
      - { min_delay: 60,  max_delay: 119, rate: 1.00, base: single_fare }
      - { min_delay: 120, max_delay: null, rate: 1.00, base: return_fare }   # À VÉRIFIER
  DR30:
    tiers: "À COMPLÉTER depuis la source officielle"
claim_channel: "Site de l'opérateur qui a causé le retard"
claim_deadline_days: 28   # À VÉRIFIER
```

```yaml
id: us/dot_refunds
jurisdiction: US
category: air
label: DOT automatic refund rule
source_urls:
  - https://www.transportation.gov/airconsumer
last_verified: 2026-11-28
kind: refund                         # ≠ compensation
triggers:
  - cancelled
  - significant_change:
      domestic_hours: 3
      international_hours: 6
conditions:
  passenger_travelled: false
  rebooking_accepted: false
amount: ticket_price_unused_portion   # + frais annexes non fournis
notes: >
  Remboursement en cash sur le moyen de paiement d'origine. Un avoir ne remplace pas
  le remboursement si le passager ne l'a pas accepté. Le DOT réexamine certaines
  règles : vérifier l'état en vigueur avant chaque mise à jour.
```

Le moteur renvoie pour chaque régime : `eligible`, `amount` (+ devise), `kind` (*compensation* ou *refund*), `confidence`, `deadline`, `missing_info`. **Il garde le meilleur régime** et mentionne les autres.

### 6.7 Rédaction des réclamations

- **Langue** : celle de l'entreprise visée (sinon anglais), avec une traduction pour l'utilisateur à côté.
- Templates Jinja2 par **type × juridiction × langue** : `templates/en/air_us_dot_refund.j2`, `templates/de/rail_db.j2`…
- Ton factuel et ferme, base juridique citée, montant et devise, délai de réponse demandé.
- Sortie : texte prêt à coller, pièces à joindre, lien vers le formulaire officiel.
- Option : brouillon Gmail (scope `gmail.compose` sur activation).

### 6.8 Suivi et escalade (par pays)

États : `detected → needs_info → ready → claimed → awaiting → paid | rejected → escalated → closed`

| Pays | Escalade typique |
|------|------------------|
| 🇫🇷 | Médiateur SNCF Voyageurs, Médiateur Tourisme et Voyage (aérien), médiateur de la consommation, SignalConso |
| 🇩🇪 | söp (Schlichtungsstelle für den öffentlichen Personenverkehr) |
| 🇪🇺 | Organismes nationaux d'application du 261 ; Centres européens des consommateurs (litiges transfrontaliers) |
| 🇬🇧 | Rail Ombudsman ; CAA / organismes ADR agréés (aérien) |
| 🇺🇸 | Plainte au DOT (aérien) ; chargeback via l'émetteur de la carte ; CFPB ; procureur général de l'État ; *small claims court* |

> Liste à vérifier et à tenir dans `rules/*/escalation.yaml`.

---

## 7. Modèle de données (SQLite)

```sql
CREATE TABLE emails (
  message_id TEXT PRIMARY KEY,
  thread_id TEXT, date_utc TEXT, sender TEXT, subject TEXT,
  language TEXT, category_guess TEXT, processed_at TEXT
);

CREATE TABLE cases (
  id INTEGER PRIMARY KEY,
  category TEXT,               -- flight | train | order | refund | settlement | ...
  title TEXT,
  facts_json TEXT,
  jurisdictions TEXT,          -- JSON : ["eu/air_261_2004", "uk/uk261"]
  best_rule_id TEXT,
  kind TEXT,                   -- compensation | refund | settlement | chargeback
  eligible INTEGER,
  amount TEXT,                 -- Decimal en texte
  currency TEXT,               -- ISO 4217
  confidence TEXT,
  deadline TEXT,
  status TEXT,
  missing_info TEXT,
  claim_language TEXT,
  draft_text TEXT,
  amount_received TEXT,
  created_at TEXT, updated_at TEXT
);

CREATE TABLE case_evidence (case_id INTEGER, message_id TEXT, PRIMARY KEY (case_id, message_id));
CREATE TABLE events (id INTEGER PRIMARY KEY, case_id INTEGER, type TEXT, payload TEXT, at TEXT);

-- V2 (US)
CREATE TABLE settlements (
  id TEXT PRIMARY KEY, name TEXT, defendant TEXT, eligibility_text TEXT,
  keywords TEXT, deadline TEXT, payout_text TEXT, proof_required INTEGER,
  official_claim_url TEXT, administrator TEXT, fetched_at TEXT
);
```

---

## 8. Commandes CLI (MVP)

```bash
chasseur init                  # profil : pays, État US, langues, devise
chasseur auth                  # OAuth Gmail (lecture seule)
chasseur scan --since 24m
chasseur scan                  # incrémental
chasseur report                # rapport Markdown/HTML, montants par devise
chasseur case 12               # détail + juridictions évaluées + preuves
chasseur answer 12 --delay 220
chasseur draft 12 --lang de    # forcer la langue de la réclamation
chasseur mark 12 paid --amount 400 --currency EUR
chasseur rules check           # liste les règles dont last_verified > 6 mois
```

---

## 9. Sécurité, vie privée, conformité

- **Scopes minimaux** : `gmail.readonly` par défaut ; `gmail.compose` sur option.
- **Tout en local** : base et cache sur ta machine.
- **Minimisation** : seuls les emails pré-filtrés partent vers l'API Claude.
- **Masquage avant tout appel LLM** : IBAN, numéros de carte, **SSN (US)**, numéros de passeport → `[MASQUÉ]`.
- **Secrets** : `.env`, `credentials.json`, `token.json` dans `.gitignore`.
- **Purge** : `chasseur purge`.
- **Si l'outil est ouvert à d'autres** :
  - 🇪🇺 RGPD (base légale, information, droit à l'effacement) ; 🇬🇧 UK GDPR ; 🇺🇸 lois d'État (ex. CCPA/CPRA en Californie).
  - Validation OAuth Google : les scopes Gmail sont « restricted » et demandent un audit de sécurité.
  - **Pas de conseil juridique** : l'outil informe et prépare ; il ne représente pas l'utilisateur. Le statut des sociétés de réclamation varie selon les pays, à vérifier avant de proposer un service payant.

---

## 10. Plan de développement

### Étape 0 – Mise en place (1 h)
Projet Python, structure, `CLAUDE.md`, projet Google Cloud + Gmail API + OAuth « Desktop app ».

### Étape 1 – Collecte + profil (2 h)
`chasseur init`, `auth`, `scan`. ✅ Voir ses emails vols/trains/commandes des 24 derniers mois.

### Étape 2 – Moteur de règles générique + juridictions (3 h)
Loader YAML, résolveur, `money.py`, tests sur les cas limites. ✅ `pytest` vert sur 261, G30, DB, Delay Repay, DOT.

### Étape 3 – Vols, 3 régimes (3 h) 🎯 *le plus gros montant*
Extracteur vol + haversine + CE 261 / UK261 / DOT refunds. ✅ Un vol MAD → BER à + 3 h 40 donne 400 € ; un vol US annulé avec avoir donne un remboursement cash.

### Étape 4 – Trains, 4 régimes (3 h)
G30, minimum UE, DB, Delay Repay. ✅ Bon montant pour chaque opérateur.

### Étape 5 – Colis et remboursements promis (2 h)

### Étape 6 – Rapport multi-devises + brouillons multilingues (3 h)

### Étape 7 – Automatisation (1 h)
Scan hebdomadaire, notification seulement si nouveau dossier ou échéance < 14 jours.

### V2
- 🇺🇸 Matching avec les *class action settlements* (§ 3.1) : alimenter la base `settlements` à partir des sites d'administrateurs ou d'agrégateurs (**vérifier leurs conditions d'utilisation** avant de les scraper ; préférer une saisie semi-manuelle ou un flux autorisé).
- 🇺🇸 Assistant *unclaimed property* (liste des États et noms à chercher, rappel annuel).
- 🇺🇸 Chargebacks (fenêtre de 60 jours), refus d'embarquement.
- Outlook / Microsoft Graph.
- PDF joints, API de statut de vol, Renfe / Trenitalia / Eurostar, rétractation, garanties, abonnements.

### V3
- Relevés bancaires (CSV/OFX ; agrégateurs : DSP2 en Europe, Plaid aux US).
- Security deposits par État US, Canada (APPR), autres pays via `rules/_template/`.
- App web multilingue.

---

## 11. `CLAUDE.md` à mettre à la racine du projet

```markdown
# Chasseur d'argent oublié (EU + UK + US)

Agent local qui scanne Gmail pour détecter l'argent dû à l'utilisateur
(vols, trains, colis, remboursements, et aux US : settlements, chargebacks)
et prépare des réclamations dans la bonne langue.

## Principes non négociables
- Le LLM EXTRAIT des faits (JSON validé par schéma). Le CODE CALCULE juridiction, droits et montants.
- Aucune juridiction en dur dans le code : tout est dans rules/<pays>/*.yaml.
- Chaque règle a source_urls + last_verified + (effective_from / effective_until).
- Montants en Decimal avec devise ISO 4217. Jamais de float. Jamais de conversion implicite.
- Heures stockées en UTC ; retards calculés en heure locale d'arrivée.
- Aucune valeur inventée : champ absent = null.
- Jamais d'envoi d'email ni de soumission de formulaire automatique.
- Jamais de remplissage de formulaire de class action à la place de l'utilisateur.
- Scope Gmail par défaut : gmail.readonly.
- Masquer IBAN / numéros de carte / SSN / passeports avant tout appel à l'API Claude.

## Stack
Python 3.12, typer, google-api-python-client, anthropic, sqlite3, jinja2, pytest.

## Commandes
- Tests : `pytest -q`
- Lancer : `python -m chasseur.cli --help`

## Conventions
- Code et commentaires en anglais ; textes utilisateur selon le profil ; réclamations
  dans la langue du destinataire.
- Tests de cas limites pour chaque règle : seuils de retard (15/29/30/59/60/119/120/179/180 min,
  3 h / 6 h US), distances (1500 / 3500 km), devises.
- Fixtures emails anonymisées par langue dans tests/fixtures/<lang>/, jamais de vrais emails.
- Ajouter un pays = copier rules/_template/ + templates/<lang>/ + tests.
```

---

## 12. À vérifier avant de coder les règles

Vérifié rapidement le 28/11/2026. À confirmer sur les sources officielles et à inscrire dans `last_verified`.

**UE**
- [ ] CE 261/2004 : seuil de 3 h, montants 250/400/600 €, périmètre (UE + Islande, Norvège, Suisse), cas des compagnies non européennes ; réforme de 2026 (application au plus tôt fin 2027, nouveaux délais de réclamation) ; délais de prescription **par pays** (ils varient beaucoup).
- [ ] UE 2021/782 (rail) : 25 % / 50 %, exclusions, correspondances.
- [ ] Rétractation 14 jours, garantie légale de 2 ans.

**France** : G30 (barème, bon d'achat, délai de réclamation), Ouigo, caution logement.
**Allemagne** : DB Fahrgastrechte (25 % / 50 %, seuil de 4 €, forfaits abonnements, délai).
**Royaume-Uni** : UK261 (montants en £), Delay Repay par opérateur (DR15 / DR30, barèmes complets, délai de 28 jours ?), Consumer Rights Act.
**États-Unis**
- [ ] Règle DOT sur les remboursements automatiques : seuils de 3 h / 6 h, frais de bagage, services annexes non fournis ; **le DOT réexamine certaines règles**, vérifier l'état en vigueur.
- [ ] Pas d'indemnisation fédérale pour retard (projet retiré en 2025) : surveiller d'éventuelles lois du Congrès.
- [ ] Refus d'embarquement involontaire : barème actuel (14 CFR Part 250).
- [ ] Fair Credit Billing Act : fenêtre de 60 jours, cas couverts.
- [ ] Unclaimed property : MissingMoney.com et sites des États non couverts.
- [ ] Class actions : sources de données autorisées, mentions légales obligatoires.

Sources de départ :
- 🇪🇺 https://europa.eu/youreurope/citizens/travel/passenger-rights/index_fr.htm · https://eur-lex.europa.eu
- 🇫🇷 https://www.sncf-connect.com/aide/retard-de-votre-train-et-remboursement · https://www.service-public.gouv.fr
- 🇩🇪 https://www.bahn.de (Fahrgastrechte)
- 🇬🇧 https://www.gov.uk/government/publications/train-operating-companies-passengers-charter-compensation
- 🇺🇸 https://www.transportation.gov/airconsumer · https://www.consumerfinance.gov · https://unclaimed.org · https://www.missingmoney.com

> ⚠️ L'outil donne une **estimation** et prépare une démarche. Ce n'est pas un conseil juridique : chaque rapport doit le dire clairement.

---

## 13. Idées pour aller plus loin

- **Compteur « Récupéré depuis le début »**, multi-devises.
- **Mode foyer** : plusieurs boîtes mail (trajets à plusieurs passagers).
- **Alerte en temps réel** : dès qu'un email « flight delayed / train en retard » arrive, rappeler de garder les preuves (photos du tableau d'affichage, reçus de repas).
- **Score de réussite par entreprise et par pays** : qui paie vite, qui exige un médiateur.
- **Contributions communautaires** : les packs de règles YAML étant ouverts, d'autres peuvent ajouter leur pays.
- **Modèle économique** (si tu le lances) : gratuit jusqu'à un certain montant récupéré, ou abonnement fixe, **sans commission**, ce qui te distingue d'AirHelp et des services de claims US.
