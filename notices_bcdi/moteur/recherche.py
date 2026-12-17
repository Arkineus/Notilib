"""Interrogation des catalogues pour tous les ISBN d'un chantier, avec reprise."""
from __future__ import annotations

import time

from . import sources as S

SOURCES = {'BnF': S.bnf, 'Sudoc': S.sudoc}


def chercher(chantier, client=None, sources=('BnF', 'Sudoc'), isbns=None,
             progres=None, arreter=None, duree=None):
    """Interroge chaque source pour les ISBN pas encore cherchés.

    `progres(fait, total, isbn)` est appelé après chaque livre ; `arreter()` renvoie True
    pour interrompre proprement (bouton « Pause ») ; `duree` limite le temps en secondes.
    Un site injoignable (`sources.Bloque`) interrompt la recherche : le message est renvoyé.
    Renvoie (nombre de livres traités, message d'erreur ou '').
    """
    client = client or S.Client(chantier)
    a_faire = isbns if isbns is not None else chantier.isbns(recherche='a_faire')
    debut = time.time()
    fait = 0
    for isbn in a_faire:
        if (arreter and arreter()) or (duree and time.time() - debut > duree):
            break
        try:
            for nom in sources:
                chantier.enregistrer_reponse(isbn, nom, SOURCES[nom](client, isbn))
        except S.Bloque as e:
            return fait, 'Le site %s ne répond pas. Vérifiez la connexion internet ou le filtrage de l\'établissement.' % e
        chantier.marquer_recherche_faite(isbn)
        fait += 1
        if progres:
            progres(fait, len(a_faire), isbn)
    return fait, ''
