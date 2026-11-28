"""Letters ready to copy. dibs never sends anything: the user reviews and sends."""

from __future__ import annotations

from dibs.registry import Item

_SIGN = "\n\nCordialement,\n[Prénom Nom]\n[Adresse]"


def _amount(it: Item) -> str:
    return it.amount.format() if it.amount else "[montant]"


def draft(it: Item) -> str:
    if it.key.startswith("a-261"):
        return (
            f"Objet : Demande d'indemnisation — {it.title}\n\nMadame, Monsieur,\n\n"
            "Le vol mentionné en objet est arrivé à destination avec un retard de plus de trois "
            "heures. Conformément aux articles 5, 6 et 7 du règlement (CE) n° 261/2004 et à la "
            "jurisprudence de la Cour de justice de l'Union européenne (arrêts Sturgeon, C-402/07, "
            "et Germanwings, C-452/13), je vous demande de bien vouloir me verser l'indemnisation "
            f"forfaitaire due, soit {_amount(it)} pour l'ensemble des passagers de la réservation.\n\n"
            f"Éléments : {it.reason}.\n\n"
            "Je vous remercie de procéder au paiement par virement sous 30 jours. À défaut, je "
            "saisirai le Médiateur Tourisme et Voyage." + _SIGN
        )
    if it.key.startswith("a-taxes"):
        return (
            f"Objet : Remboursement des taxes d'un billet non utilisé — {it.title}\n\n"
            "Madame, Monsieur,\n\nJe n'ai pas effectué le vol mentionné en objet. Je vous demande "
            "le remboursement des taxes et redevances individualisées acquittées lors de l'achat "
            f"(estimation : {_amount(it)}), conformément au Code de la consommation." + _SIGN
        )
    if it.family == "B":
        due = f" au plus tard le {it.due_date:%d/%m/%Y}" if it.due_date else ""
        return (
            f"Objet : Relance — {it.title}\n\nMadame, Monsieur,\n\n"
            f"Vous m'avez indiqué un versement de {_amount(it)}{due}. À ce jour, je n'ai rien reçu.\n\n"
            "Je vous remercie de procéder au paiement sous 8 jours et de m'en adresser la preuve "
            "(date et référence du virement). À défaut, je saisirai le médiateur compétent." + _SIGN
        )
    if it.family == "D":
        end = f" (délai ouvert jusqu'au {it.deadline_operator:%d/%m/%Y})" if it.deadline_operator else ""
        return (
            f"Objet : Résiliation sans frais — refus des modifications contractuelles\n\n"
            f"Madame, Monsieur,\n\nSuite à votre notification de hausse tarifaire{end}, je refuse "
            "ces nouvelles conditions et résilie mon contrat sans frais ni pénalité, conformément à "
            "l'article L224-33 du Code de la consommation." + _SIGN
        )
    if it.family == "C":
        return (
            f"Objet : Prélèvement après résiliation — {it.title}\n\nMadame, Monsieur,\n\n"
            f"Mon contrat a pris fin ({it.reason}). Je constate un prélèvement postérieur de "
            "[montant] le [date], qui n'est pas dû. Je vous demande de me le rembourser sous 8 jours."
            + _SIGN
        )
    raise ValueError(f"no template for {it.key}")
