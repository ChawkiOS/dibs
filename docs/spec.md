# 💸 Le chasseur d'argent oublié

> Un agent qui lit tes emails, repère **tout l'argent qui devrait te revenir** (droits que tu ignores, remboursements promis jamais arrivés, contrats résiliés encore facturés, soldes qui dorment), **vérifie les faits sur des sources externes**, et prépare la démarche — sans jamais rien envoyer à ta place.

Document de cadrage pour un développement avec Claude Code.
Version 3 — 28 novembre 2026 (v1 : `docs/archive/spec-v1.md`).
**Les règles juridiques et les barèmes doivent être revérifiés avant mise en production** (voir § 13).

---

## 0. Ce qui a changé

| Version | Changement |
|---|---|
| v2 | Vérification du **statut réel des vols** par API ; **deux délais** (prescription / délai opérateur) ; MVP recentré sur la France ; calcul par passager ; détection du « déjà récupéré » ; accès aux emails sans audit Google ; planning réaliste |
| **v3** | **L'agent ne se limite plus aux transports.** Le test élargi (§ 12) a montré que le plus gros gisement est ailleurs : **les promesses de paiement que personne ne vérifie** (séquestre immobilier, remboursement d'assurance, remboursements marchands). La v3 organise l'agent autour de **6 familles de créances** et d'un mécanisme central : le **registre des sommes attendues** (§ 5) |

---

## 1. Le problème et le positionnement

L'argent qui devrait te revenir se perd de six façons :

| Famille | Exemple réel ou typique | Pourquoi on le perd |
|---|---|---|
| **A. Droits ignorés** | Vol arrivé +3 h 20 → 400 € par passager ; taxes d'un billet non utilisé | On ne sait pas qu'on y a droit |
| **B. Promesses non tenues** | « Vous serez remboursé de 62,40 € sous 15 jours » ; « le notaire va restituer le séquestre » | Personne ne vérifie que l'argent est **vraiment arrivé** |
| **C. Contrats terminés encore facturés** | Salle de sport résiliée, prélèvement le mois suivant | La résiliation est confirmée, on oublie de surveiller |
| **D. Fenêtres de sortie sans frais** | Hausse de tarif box : 4 mois pour résilier sans frais | La fenêtre se ferme sans qu'on s'en rende compte |
| **E. Soldes et avoirs dormants** | Avoir compagnie aérienne, carte cadeau, solde de plateforme, compte bancaire inactif | Ça expire ou ça dort |
| **F. Trop-perçus** | Régularisation d'énergie en ta faveur, mutuelle non remboursée | Le crédit reste chez le fournisseur |

**Ce que fait l'agent** : il détecte, **vérifie les faits lui-même** (statut réel d'un vol, arrivée réelle d'un paiement, absence de prélèvement après une résiliation), calcule, prépare la démarche, suit les délais.

**Ce qu'il ne fait pas** : il ne plaide pas. En cas de refus, il prépare l'escalade (médiateur, organisme compétent). Message honnête : *« On trouve ce qui t'est dû et on prépare tout. Certains refusent au premier envoi : on te guide pour l'étape suivante. »*

---

## 2. Principes non négociables

1. **Le LLM extrait, le code décide.** Claude lit les emails et produit des faits structurés (JSON validé). Éligibilité, montants et délais sont calculés en Python déterministe à partir de règles versionnées.
2. **Chaque fait a une source** : un email (`message_id`), une API (`provider` + `fetched_at`), un relevé, ou l'utilisateur. Un fait sans source n'existe pas.
3. **Vérifier avant d'affirmer.** Un retard de vol est confirmé par une source de statut réel ; un paiement promis n'est « reçu » qu'avec une **preuve de paiement** ; un contrat n'est « bien terminé » qu'en l'**absence de facturation** après la date de fin.
4. **Aucune règle en dur dans le code.** Tout est dans `rules/<pays>/*.yaml`, avec `source_urls` et `last_verified`.
5. **Rien n'est envoyé sans validation explicite.**
6. **Minimisation des données.** Seuls les emails pré-filtrés partent vers l'API Claude, après masquage (IBAN, carte, passeport). Les API externes ne reçoivent que le strict nécessaire (ex. numéro de vol + date).

---

## 3. Périmètre

### 3.1 MVP — résident France

| Famille | Créance | Base (à vérifier, § 13) | Vérification |
|---|---|---|---|
| **A** | Vol retardé ≥ 3 h, annulé, refus d'embarquement | CE 261/2004 — 250 / 400 / 600 € **par passager** | API statut de vol (§ 6.1) |
| **A** | Taxes d'un billet d'avion non utilisé | Code de la consommation (art. L224-66 et s.) | Réservation sans embarquement |
| **A** | Train en retard | SNCF G30 · minimum UE (Règl. 2021/782) | Email SNCF / Ouigo |
| **B** | **Remboursement promis** (marchand, assurance, plateforme, opérateur) | Engagement écrit du débiteur | **Preuve de paiement** (§ 6.2) |
| **B** | **Séquestre / dépôt versé pour un achat immobilier non abouti** (condition suspensive de prêt) | Code de la consommation (art. L313-41) : restitution, intérêts majorés après 15 jours | Preuve de paiement |
| **B** | Dépôt de garantie d'un logement loué | Loi du 6 juillet 1989, art. 22 : 1 ou 2 mois, majoration de 10 % du loyer par mois de retard | Preuve de paiement |
| **C** | Contrat résilié encore facturé (abonnement, assurance, salle de sport, box) | Contrat + preuve de résiliation | Factures / prélèvements après la date de fin (§ 6.3) |
| **D** | Fenêtre de résiliation sans frais après hausse de tarif (télécom, box) | Code de la consommation, art. L224-33 : 4 mois | Date du courriel de notification |

### 3.2 V2

- **E. Soldes dormants** : avoirs et bons d'achat (dates d'expiration), cartes cadeaux, soldes de plateformes (PayPal, Klarna, revente de billets…), et rappel annuel de recherche sur **Ciclade** (comptes bancaires inactifs, assurances-vie non réclamées, loi Eckert) — recherche faite par l'utilisateur.
- **F. Trop-perçus** : régularisations d'énergie en ta faveur, remboursements d'impôt, décomptes mutuelle / Assurance maladie non remboursés.
- **D.** Résiliation d'assurance après un an (loi Hamon), mutuelle (résiliation infra-annuelle).
- 🇬🇧 UK261, Delay Repay ; 🇩🇪 Deutsche Bahn ; 🇺🇸 remboursements DOT, chargebacks, *class actions*, *unclaimed property*.
- Rétractation 14 jours, garantie légale de conformité, colis non livrés.

### 3.3 V3

**Relevés bancaires** (DSP2 / agrégateur) : c'est ce qui rend les familles B, C et F **entièrement vérifiables** (voir § 6.2). Cautions de location de voiture, app web multi-utilisateurs.

### 3.4 Ce que l'agent ne fait **jamais**

- ❌ Envoyer un email, résilier un contrat ou soumettre un formulaire sans validation explicite.
- ❌ Saisir des identifiants, un IBAN, un numéro de carte.
- ❌ Supprimer ou modifier un email.
- ❌ Affirmer un fait (retard, paiement reçu, prélèvement indu) sans source.

---

## 4. Expérience utilisateur

### 4.1 Parcours

```
1er lancement
   └─ Profil : pays de résidence, langues
   └─ Accès aux emails (§ 9)
   └─ Scan des 36 derniers mois
   └─ Vérifications automatiques (vols, preuves de paiement, facturation après résiliation)
   └─ Rapport

Ensuite, chaque semaine
   └─ Scan incrémental
   └─ Mise à jour du registre des sommes attendues (échéances dépassées ?)
   └─ Notification seulement si nouveau dossier, échéance dépassée, ou fenêtre qui se ferme < 14 jours
```

### 4.2 Le rapport (exemple fictif)

```
💸 Argent qui devrait te revenir : 1 112,40 € + 1 montant inconnu

🔴 PROMESSES NON TENUES — échéance dépassée, aucune preuve de paiement
  • 🏠 Séquestre achat immobilier (prêt refusé) — restitution annoncée le 03/03
    → montant à lire dans le compromis · aucune preuve de réception en 9 mois
    → Vérifie ton relevé. Si rien : relance au notaire (brouillon prêt)
  • 🚗 Assureur X, résiliation — 62,40 € promis « sous 15 jours » le 02/10
    → échéance 17/10 dépassée · aucune preuve trouvée · [J'ai reçu] [Relancer]

🟠 À RÉCLAMER
  • ✈️ Vol XX1234 Paris → Tunis, 14/09 — arrivée réelle +3 h 22 (API, in-block)
    → 250 € × 2 passagers = 500 € (CE 261, < 1 500 km) · prescription ~09/2031
  • 🎫 Billet non utilisé XX5678 — taxes ~45 € × 2 passagers

⏳ FENÊTRES QUI SE FERMENT
  • 📶 Box internet : +3 €/mois → résiliation sans frais jusqu'au 05/02 (L224-33)

👀 À SURVEILLER
  • 🏋️ Abonnement sport résilié au 10/11 → tout prélèvement après = indu

🟢 DÉJÀ RÉCUPÉRÉ
  • 🎫 Revente de billets — 210 € reçus via PayPal
  • 🏠 Remboursement location — 48,00 € via Klarna

ℹ️ Vérifiés sans droit : 2 vols (retards de 35 min et ~1 h)
```

Points clés : chaque ligne affiche **sa source**, la **raison** pour laquelle elle est là (« aucune preuve trouvée »), et **l'action suivante**. Les sommes déjà reçues ne sont jamais proposées à nouveau.

### 4.3 Interface

| Phase | Interface | Pourquoi |
|---|---|---|
| Phase 0 | **Skill Claude Code + connecteur Gmail** | Zéro infra : valider sur sa propre boîte ✅ fait (§ 12) |
| MVP | **CLI Python + rapport HTML local** | Pipeline reproductible, testable, déterministe |
| V3 | App web | Seulement si l'audit Google est financé (§ 9) |

---

## 5. Architecture

### 5.1 Le mécanisme central : le registre des sommes attendues

Tous les dossiers, quelle que soit leur famille, se ramènent à **une somme attendue** avec un état :

```
             ┌─────────────┐
 détection → │  attendue   │── échéance passée, pas de preuve ──→ ┌───────────┐
             │ (expected)  │                                      │  en retard │→ relance → escalade
             └──────┬──────┘                                      │ (overdue)  │
                    │ preuve de paiement trouvée                  └───────────┘
                    ▼
             ┌─────────────┐
             │   reçue     │
             │ (received)  │
             └─────────────┘
```

- **Famille A** (droits ignorés) : la somme devient « attendue » une fois la réclamation envoyée.
- **Famille B** (promesses) : elle est « attendue » **dès l'email de promesse**, avec l'échéance annoncée (« sous 15 jours ») ou une échéance par défaut fixée par la règle.
- **Famille C** (contrats terminés) : on attend **zéro** facturation après la date de fin ; toute facturation crée une somme à récupérer.
- **Famille D** (fenêtres) : pas une somme, une **date limite d'action**, suivie dans le même registre.

### 5.2 Pipeline

```
┌────────────┐  ┌────────────┐  ┌──────────────┐  ┌──────────────────┐
│ Collecteur │→ │ Pré-filtre │→ │ Extracteur   │→ │ Fusion en dossiers│
│ emails     │  │ expéditeurs│  │ Claude→JSON  │  │ (voyage, contrat, │
└────────────┘  └────────────┘  └──────────────┘  │  transaction)     │
                                                  └────────┬─────────┘
                                                           ▼
┌────────────┐  ┌────────────┐  ┌──────────────┐  ┌──────────────────┐
│ Rapport    │← │ Rédacteur  │← │ Moteur de    │← │ Vérificateurs     │
│ HTML/MD    │  │ démarches  │  │ règles YAML  │  │ (§ 6)             │
└────────────┘  └────────────┘  └──────┬───────┘  └──────────────────┘
                                       ▼
                              ┌──────────────────┐
                              │ Registre des     │
                              │ sommes attendues │
                              └──────────────────┘
```

1. **Collecte** ciblée **par expéditeur** et par catégorie (`data/senders.yaml` : compagnies, SNCF, assureurs, opérateurs, notaires et agences, plateformes de paiement, banques). Les mots-clés seuls (« remboursement ») ramènent surtout du bruit (§ 12).
2. **Pré-filtre** sans LLM : expéditeurs connus, regex (numéros de vol, références, montants, « sous X jours », « résilié au »). Objectif : ~90 % d'emails en moins envoyés à Claude.
3. **Extraction** : un appel Claude par fil, schéma selon la catégorie (§ 5.4). Lire d'abord les **données structurées schema.org** quand elles existent (réservations de vol, commandes).
4. **Fusion** en dossiers : voyage `(compagnie, vol, date)`, contrat `(fournisseur, n° de contrat)`, transaction `(marchand, référence)`.
5. **Vérificateurs** (§ 6).
6. **Moteur de règles** : éligibilité, montant, délais.
7. **Registre** : mise à jour des états.
8. **Rédaction** : réclamation, relance ou lettre de résiliation, dans la langue du destinataire, base juridique citée.

### 5.3 Stack

Python 3.12 · `typer` · `google-api-python-client` · `anthropic` (sortie structurée) · `httpx` · `sqlite3` · `jinja2` · `pytest`. Montants en `Decimal` + ISO 4217. Heures en UTC en base.

### 5.4 Schémas d'extraction

**Promesse de paiement** (famille B) — le plus important :
```json
{
  "kind": "promised_payment",
  "debtor": "Assureur X",
  "debtor_category": "insurer",
  "amount": "62.40",
  "currency": "EUR",
  "amount_known": true,
  "reason": "résiliation contrat auto, prorata de prime",
  "reference": "contrat n° …",
  "promised_on": "2026-10-02",
  "promised_delay_text": "sous 15 jours",
  "due_date": "2026-10-17",
  "channel": "virement bancaire",
  "evidence_message_ids": ["…"],
  "confidence": "high"
}
```

**Fin de contrat** (famille C) :
```json
{
  "kind": "contract_end",
  "provider": "Salle de sport X",
  "contract_label": "Accès illimité avec engagement",
  "end_date": "2026-11-10",
  "notice_included": true,
  "last_amount": null,
  "evidence_message_ids": ["…"]
}
```

**Fenêtre d'option** (famille D) :
```json
{
  "kind": "option_window",
  "provider": "Opérateur box X",
  "trigger": "price_increase",
  "monthly_delta": "3.29",
  "notified_on": "2026-10-07",
  "window_end": "2027-02-07",
  "legal_basis_cited": "L224-33",
  "evidence_message_ids": ["…"]
}
```

**Vol** (famille A) : voir § 6.1. Règles communes du prompt : rien inventé (absent = `null`), devise d'origine, dates explicites, `message_id` pour chaque fait.

---

## 6. Les vérificateurs ⭐

Le cœur de l'agent : **ne jamais conclure à partir d'un seul email.** Chaque famille a son vérificateur.

| Famille | Question | Vérificateur | Source principale |
|---|---|---|---|
| A — vols | « L'avion est-il vraiment arrivé avec ≥ 3 h de retard ? » | `FlightStatusVerifier` | API de statut de vol |
| A — trains | « Le train a-t-il eu du retard ? » | `RailDelayVerifier` | Email opérateur, open data (V2) |
| B — promesses | « L'argent promis est-il arrivé ? » | `PaymentProofVerifier` | Emails de paiement, puis relevés (V3) |
| C — contrats | « Ai-je été facturé après la fin ? » | `PostTerminationBillingVerifier` | Factures, puis relevés (V3) |
| D — fenêtres | « La fenêtre est-elle encore ouverte ? » | Calcul de date | Email de notification |
| E — soldes | « Ce solde existe-t-il encore, expire-t-il quand ? » | `BalanceVerifier` | Emails de la plateforme, utilisateur |

### 6.1 Vols : statut réel

**Ce qu'on cherche** : l'heure d'arrivée réelle au sens du 261, soit l'ouverture d'au moins une porte (CJUE, *Germanwings*, C-452/13). La donnée la plus proche est l'arrivée au parking (*in-block*), pas l'atterrissage.

**Cascade de sources :**

| Ordre | Source | Fiabilité |
|---|---|---|
| 1 | **API de statut historique** (interface `FlightStatusProvider` ; implémentations AeroDataBox, FlightAware AeroAPI) | Haute |
| 2 | Deuxième API ou page publique, **seulement** en zone limite ou si divergence | Moyenne |
| 3 | Email de l'opérateur : signal (« retardé », départ *estimé*), jamais une preuve d'arrivée | Faible |
| 4 | Utilisateur (capture, attestation) | Variable |

> ⚠️ **Constaté** : une recherche web « numéro de vol + date » ne suffit pas. Aucune page publique ne donnait la date recherchée, et les trackers se contredisaient sur les jours voisins.

**Règle de décision :**
```python
def classify_arrival_delay(delay_min: int, sources: list[StatusSource]) -> Verdict:
    if not sources:
        return Verdict.UNKNOWN
    if sources[0].kind == "runway":
        delay_min += 5                     # marge de roulage, à calibrer
    if delay_min >= 195:
        return Verdict.ELIGIBLE_HIGH
    if delay_min >= 165:                   # zone limite 2 h 45 – 3 h 15
        return Verdict.ELIGIBLE_HIGH if agree(sources, min_count=2) else Verdict.NEEDS_CONFIRMATION
    return Verdict.NOT_ELIGIBLE
```

**Coût et vie privée** : une requête par vol, mise en cache, interrogée à J+2. Seuls `(numéro de vol, date)` sont envoyés. Pas de scraping de trackers commerciaux.

### 6.2 Promesses : preuve de paiement

Une promesse est **tenue** seulement si on trouve une **preuve de paiement** qui correspond.

**Sources de preuve, par ordre de fiabilité :**

| Ordre | Source | Disponible |
|---|---|---|
| 1 | Relevé bancaire (agrégateur DSP2) | V3 |
| 2 | Email de la plateforme de paiement (PayPal, Klarna, Lydia…) | MVP |
| 3 | Notification bancaire par email (virement reçu) | MVP — **incomplet** : beaucoup de banques n'envoient un email que pour les virements instantanés |
| 4 | Email du débiteur « remboursement effectué » | MVP — preuve d'**émission**, pas de réception |
| 5 | Confirmation de l'utilisateur (« J'ai reçu ») | MVP |

**Règle de rapprochement :**
```python
def match_payment(promise: Promise, candidates: list[PaymentEvent]) -> Match | None:
    for p in candidates:
        if p.date < promise.promised_on:
            continue
        if promise.amount_known and abs(p.amount - promise.amount) > Decimal("0.01"):
            continue
        if not (same_payer(p, promise.debtor) or p.reference_matches(promise.reference)):
            continue
        return Match(p, confidence="high" if p.source_rank <= 2 else "medium")
    return None
```

**États :**
- Preuve trouvée → `received`.
- Échéance dépassée + aucune preuve → `overdue` → l'agent **demande d'abord à l'utilisateur** (« As-tu reçu 62,40 € de X vers le 17/10 ? »), car l'absence d'email n'est pas une preuve d'absence de paiement tant que les relevés ne sont pas branchés.
- `overdue` confirmé → brouillon de relance, puis escalade (médiateur de l'assurance, de la consommation, notaire / chambre des notaires…).

**Échéances par défaut** quand la promesse n'en donne pas (dans les YAML, à vérifier) : séquestre immobilier « immédiat » (intérêts majorés après 15 jours suivant la demande) ; dépôt de garantie de location 1 ou 2 mois ; marchand 14 jours ; à défaut 30 jours.

### 6.3 Contrats terminés : facturation après la fin

- On enregistre `end_date` à partir de l'email de résiliation.
- **MVP** : toute facture ou demande de paiement reçue par email **après** `end_date` → alerte « facturation après résiliation ».
- **V3** : tout prélèvement du même créancier après `end_date` sur le relevé → somme indue à récupérer, brouillon de réclamation avec la preuve de résiliation jointe.
- Prendre en compte le préavis (« résilié pour le 10/11 prenant en compte 4 semaines de préavis ») : la date utile est la date de **fin effective**, pas la date de la demande.

### 6.4 Trains

SNCF / Ouigo : l'email de retard ou l'invitation G30 fait foi. Sinon, open data de régularité (V2), sinon l'utilisateur.

---

## 7. Délais : trois notions distinctes

| Champ | Signification | Exemples (à vérifier) |
|---|---|---|
| `deadline_legal` | **Prescription** : au-delà, plus d'action possible | 261 : France ~5 ans (dépend du pays où l'on agit, CJUE *Rehder* C-204/08) ; créances civiles en France : 5 ans en général |
| `deadline_operator` | **Délai imposé** par l'opérateur ou une règle spéciale, souvent court | Delay Repay : 28 jours ; G30 : délai SNCF ; fenêtre L224-33 : 4 mois |
| `due_date` | **Date à laquelle l'argent aurait dû arriver** (famille B) | « sous 15 jours » ; dépôt de garantie : 1 ou 2 mois |

Priorité du rapport : `deadline_operator` proche > `due_date` dépassée > `deadline_legal` proche.

---

## 8. Moteur de règles

### 8.1 Packs YAML

```
rules/
├── eu/   air_261_2004.yaml · rail_2021_782.yaml
├── fr/   sncf_g30.yaml · ouigo.yaml · unused_ticket_taxes.yaml
│         promised_payment_defaults.yaml · real_estate_escrow.yaml
│         rental_deposit.yaml · telecom_price_change.yaml
│         contract_termination.yaml · prescription.yaml
├── uk/   (V2)   us/ (V2)
└── _template/
```

### 8.2 Exemple : séquestre d'un achat immobilier non abouti

```yaml
id: fr/real_estate_escrow
jurisdiction: FR
family: B
kind: promised_payment
label: Restitution des sommes versées (condition suspensive de prêt non réalisée)
source_urls:
  - https://www.legifrance.gouv.fr          # art. L313-41 C. conso — page exacte à renseigner
last_verified: 2026-11-28                  # À VÉRIFIER : conditions, point de départ des intérêts
detect:
  any_of:
    - email_mentions: [séquestre, "dépôt de garantie", "restitution de l'apport"]
    - context: [compromis, "condition suspensive", "refus de prêt"]
due:
  default: immediate
  interest_after_days_from_request: 15     # taux légal majoré de moitié — À VÉRIFIER
amount_source: [compromis, email_notaire, user]
escalation:
  - notaire_relance
  - chambre_des_notaires
draft_templates: [fr/escrow_reminder_notary.j2]
```

### 8.3 Exemple : hausse de tarif télécom

```yaml
id: fr/telecom_price_change
jurisdiction: FR
family: D
kind: option_window
source_urls:
  - https://www.legifrance.gouv.fr          # art. L224-33 C. conso
last_verified: 2026-11-28
detect:
  sender_category: telecom
  email_mentions: ["L.224-33", "augmentera", "modification de votre abonnement"]
window:
  from: notified_on
  months: 4
value_estimate: monthly_delta * 12
action: "Résilier sans frais ou négocier ; motif « Refus des modifications contractuelles »"
```

### 8.4 Exemple : CE 261 (inchangé depuis la v2)

```yaml
id: eu/air_261_2004
family: A
kind: compensation
scope: { departure_in: EU_261_AREA, or_arrival_in_with_eu_carrier: EU_261_AREA }
triggers: { arrival_delay_min: 180, cancellation_notice_days_lt: 14, denied_boarding: true }
per_passenger: true
amounts_eur:
  - { max_km: 1500, amount: 250 }
  - { max_km: 3500, amount: 400 }
  - { max_km: null, amount: 600 }
exclusions: [extraordinary_circumstances]   # signalé, jamais tranché par le code
```

---

## 9. Accès aux emails sans être bloqué par Google

Les scopes Gmail en lecture sont « restricted » : une app publique doit passer un audit de sécurité annuel (CASA).

| Phase | Accès | Audit ? |
|---|---|---|
| Phase 0 | Connecteur Gmail de Claude | Non |
| MVP perso | Ton propre projet Google Cloud, app en mode « test » (≤ 100 utilisateurs de test) | Non |
| Bêta | Import d'archive (Google Takeout `.mbox`) ou adresse de transfert | Non |
| Public | OAuth Gmail + Outlook | **Oui** : à budgéter |

---

## 10. Modèle de données (SQLite)

```sql
CREATE TABLE emails (message_id TEXT PRIMARY KEY, thread_id TEXT, date_utc TEXT,
  sender TEXT, subject TEXT, category TEXT, processed_at TEXT);

-- Dossiers sources
CREATE TABLE trips (id INTEGER PRIMARY KEY, carrier TEXT, number TEXT, service_date TEXT,
  booking_ref TEXT, origin TEXT, destination TEXT, scheduled_arr_utc TEXT, facts_json TEXT,
  UNIQUE (carrier, number, service_date));
CREATE TABLE passengers (trip_id INTEGER, label TEXT, ticket_amount TEXT, taxes_amount TEXT,
  currency TEXT, PRIMARY KEY (trip_id, label));
CREATE TABLE contracts (id INTEGER PRIMARY KEY, provider TEXT, contract_ref TEXT, label TEXT,
  end_date TEXT, monthly_amount TEXT, status TEXT, UNIQUE (provider, contract_ref));

-- Faits vérifiés
CREATE TABLE flight_status (carrier TEXT, number TEXT, service_date TEXT, provider TEXT,
  actual_arr_utc TEXT, arr_kind TEXT, status TEXT, raw_json TEXT, fetched_at TEXT,
  PRIMARY KEY (carrier, number, service_date, provider));
CREATE TABLE payment_events (             -- tout argent reçu détecté
  id INTEGER PRIMARY KEY, source TEXT,    -- bank_statement | paypal | klarna | bank_email | debtor_email | user
  payer TEXT, amount TEXT, currency TEXT, date TEXT, reference TEXT, message_id TEXT);
CREATE TABLE billing_events (             -- toute facturation détectée
  id INTEGER PRIMARY KEY, contract_id INTEGER, source TEXT, amount TEXT, date TEXT, message_id TEXT);

-- Le registre (§ 5.1)
CREATE TABLE expected_money (
  id INTEGER PRIMARY KEY,
  family TEXT,                            -- A | B | C | D | E | F
  rule_id TEXT, trip_id INTEGER, contract_id INTEGER,
  debtor TEXT, passenger_label TEXT,
  amount TEXT, currency TEXT, amount_known INTEGER,
  confidence TEXT, verdict_source TEXT,
  due_date TEXT, deadline_operator TEXT, deadline_legal TEXT,
  status TEXT,                            -- detected | needs_confirmation | ready | claimed | expected
                                          -- | overdue | received | rejected | escalated | closed
  matched_payment_id INTEGER,
  draft_text TEXT, created_at TEXT, updated_at TEXT);

CREATE TABLE evidence (expected_id INTEGER, kind TEXT, ref TEXT);
CREATE TABLE events (id INTEGER PRIMARY KEY, expected_id INTEGER, type TEXT, payload TEXT, at TEXT);
```

---

## 11. Plan de développement

| Phase | Contenu | Critère de sortie | Durée |
|---|---|---|---|
| **0. Validation** | Scan manuel guidé de sa propre boîte | ✅ *fait le 28/11, § 12* | 1 soirée |
| **1. Socle** | Projet, `CLAUDE.md`, OAuth (projet GCP perso), collecte par expéditeurs, cache | Emails des 36 derniers mois en base, triés par catégorie | 2–3 soirées |
| **2. Extraction + fusion** | Schémas vol / promesse / fin de contrat / fenêtre / paiement reçu ; fusion en dossiers | Chaque dossier réel = 1 entrée, bons montants | 3–4 soirées |
| **3. Registre + preuves de paiement** | `expected_money`, `payment_events`, rapprochement, états | Les 3 « déjà récupérés » du test sont reconnus ; les 2 promesses sans preuve sont `overdue` | 3 soirées |
| **4. Vols** | `FlightStatusProvider` + 1 fournisseur + cache + règle | Retard réel confirmé à ± 5 min sur les vols testés | 2–3 soirées |
| **5. Règles FR** | 261, taxes, G30/Ouigo, séquestre, dépôt de garantie, L224-33, prescription ; tests de seuils | `pytest` vert | 3–4 soirées |
| **6. Rapport + démarches** | Rapport HTML, brouillons (réclamation, relance, résiliation) | Une démarche réelle envoyée (à la main) | 2–3 soirées |
| **7. Automatisation** | Scan hebdo, échéances, notifications | Tourne 4 semaines sans intervention | 1 soirée |

**Total MVP : 4 à 5 semaines de soirées.** La vérification juridique (§ 13) fixe le rythme plus que le code.

---

## 12. Test terrain (novembre 2026)

Un passage manuel en lecture seule sur une boîte mail réelle (~24 mois) a guidé la v2 et la v3.
Les résultats détaillés restent privés ; voici ce qui a été trouvé, par famille :

| Famille | Trouvé | Statut |
|---|---|---|
| B | Restitution d'un séquestre immobilier annoncée, **sans aucune preuve de réception** depuis plus d'un an | À vérifier en priorité (plusieurs milliers d'euros possibles) |
| B | Remboursement d'assurance « sous 15 jours », sans preuve de réception | À vérifier sur relevé |
| C | Abonnement résilié avec date de fin effective (préavis inclus) | À surveiller |
| D | Hausse de tarif télécom ouvrant 4 mois de résiliation sans frais | Fenêtre ouverte |
| A / B | Taxes de billet non utilisé, revente de billets, remboursement de location | Déjà reçus |
| A | Deux vols retardés (35 min, ~1 h au départ estimé) | Non éligibles |

### Enseignements intégrés en v2 / v3

1. **Le plus gros enjeu n'était pas un vol mais une promesse non vérifiée** → la famille B et le registre des sommes attendues deviennent le cœur du produit.
2. **Les emails bancaires ne suffisent pas à prouver un paiement** (beaucoup de virements ne génèrent aucun email) → en MVP l'agent **demande** avant de conclure ; en V3, les relevés rendent la vérification complète.
3. **Les emails de résiliation contiennent la vraie date de fin** (préavis inclus).
4. **Les entreprises citent elles-mêmes la base légale** (« article L224-33 ») → signal d'extraction fiable.
5. Les emails de vol annoncent un **départ estimé**, jamais l'arrivée réelle → API de statut obligatoire ; une recherche web ne suffit pas.
6. Une bonne part des dossiers était **déjà réglée** → le rapprochement « déjà reçu » évite les fausses alertes.
7. Les requêtes par mot-clé ramènent surtout du bruit → **collecte par expéditeur**.

---

## 13. À vérifier avant de coder les règles

**Transports**
- [ ] CE 261 : seuils, montants, périmètre, réforme de 2026 (application, nouveaux délais).
- [ ] Définition de l'heure d'arrivée (CJUE C-452/13) vs champs des API (*in-block* / *runway*).
- [ ] Prescription 261 par pays ; compétence (CJUE C-204/08).
- [ ] Taxes de billets non utilisés : article exact, délai, frais retenus autorisés.
- [ ] G30, Ouigo, Règlement 2021/782.
- [ ] API de vols : couverture historique, tarifs, champs, conditions d'utilisation.

**Promesses, contrats, fenêtres**
- [ ] **Art. L313-41 C. conso** : sommes versées avant réalisation de la condition suspensive de prêt — délai de restitution, intérêts (taux légal majoré de moitié ?), point de départ.
- [ ] **Dépôt de garantie** (loi de 1989, art. 22) : 1 / 2 mois, majoration de 10 % du loyer par mois de retard.
- [ ] **Assurance** : remboursement de la prime au prorata après résiliation (Code des assurances), délai.
- [ ] **Art. L224-33 C. conso** : 4 mois, modalités.
- [ ] Loi Hamon (assurance après un an), résiliation infra-annuelle des complémentaires santé.
- [ ] Délai de remboursement après rétractation ou annulation chez un marchand.
- [ ] Prescription des créances civiles (droit commun, 5 ans).

**Soldes dormants (V2)**
- [ ] Ciclade / loi Eckert : délais de transfert à la Caisse des dépôts, procédure de réclamation.
- [ ] Durée de validité des avoirs et bons d'achat (transport, commerce).

**Escalade FR** : médiateurs (assurance, consommation, Tourisme et Voyage, SNCF Voyageurs, communications électroniques), chambre des notaires, Centres européens des consommateurs.

Sources de départ : https://www.legifrance.gouv.fr · https://www.service-public.gouv.fr · https://eur-lex.europa.eu · https://www.ciclade.fr · https://flightaware.com/commercial/aeroapi/ · https://aerodatabox.com

> ⚠️ L'outil donne une **estimation** et prépare une démarche. Ce n'est pas un conseil juridique : chaque rapport doit le dire.

---

## 14. `CLAUDE.md` à mettre à la racine du projet

```markdown
# Chasseur d'argent oublié

Agent local : scanne les emails, repère l'argent qui devrait revenir à l'utilisateur
(6 familles : A droits ignorés, B promesses non tenues, C contrats terminés encore facturés,
D fenêtres de sortie sans frais, E soldes dormants, F trop-perçus), vérifie les faits sur des
sources externes et prépare les démarches. MVP : résident France, familles A à D.

## Principes non négociables
- Le LLM EXTRAIT des faits (JSON validé). Le CODE CALCULE éligibilité, montants, délais.
- Chaque fait a une source : message_id, provider d'API (+ fetched_at), relevé ou saisie utilisateur.
- Tout dossier aboutit dans le registre expected_money avec un état explicite.
- Une promesse n'est "received" qu'avec une preuve de paiement rapprochée (payment_events).
  Sans relevé bancaire, l'absence d'email ≠ absence de paiement : demander à l'utilisateur
  avant de passer en "overdue" confirmé.
- Un contrat terminé se surveille à partir de sa date de fin EFFECTIVE (préavis inclus).
- Un retard de vol vient de FlightStatusProvider (arrivée in-block), jamais d'un email d'annonce.
  Zone 2h45–3h15 → deux sources concordantes ou needs_confirmation.
- Calculs PAR PASSAGER pour les vols.
- Trois délais distincts : deadline_operator, due_date, deadline_legal.
- Aucune règle en dur : rules/<pays>/*.yaml avec source_urls + last_verified + effective_from/until.
- Montants en Decimal + ISO 4217. Jamais de float, jamais de conversion implicite.
- Jamais d'envoi d'email, de résiliation ni de formulaire automatique.
- Masquer IBAN / carte / passeport avant tout appel à l'API Claude.
- API externes : données minimales (ex. vols : numéro + date uniquement).

## Stack
Python 3.12, typer, google-api-python-client, anthropic, httpx, sqlite3, jinja2, pytest.

## Commandes
- Tests : `pytest -q`
- Lancer : `python -m chasseur.cli --help`

## Conventions
- Code et commentaires en anglais ; rapport en français ; démarches dans la langue du destinataire.
- Tests de seuils : retards 164/165/179/180/194/195 min ; distances 1500/3500 km ; 1 vs 2 passagers ;
  échéances J-1 / J / J+1 ; montant exact vs ±0,01 € au rapprochement ; facturation la veille /
  le jour / le lendemain de la date de fin d'un contrat.
- Fixtures anonymisées dans tests/fixtures/, jamais de vrais emails. Réponses d'API enregistrées
  (pas d'appel réseau dans les tests).
```

---

## 15. Pistes pour plus tard

- **Relevés bancaires** (V3) : rendent les familles B, C et F entièrement automatiques.
- **Dettes qui génèrent des frais** : signaler les impayés avant recouvrement.
- **Alerte en temps réel** : dès qu'un email « vol retardé » ou « remboursement sous X jours » arrive, l'inscrire au registre et rappeler de garder les preuves.
- **Mode foyer** : plusieurs boîtes, dossiers partagés (voyages, logement).
- **Score par débiteur** : qui tient ses promesses dans les délais, qui exige une relance.
- **Packs de règles ouverts** : la communauté ajoute ses pays.
