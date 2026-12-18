"""Écriture du fichier MémoNotices (XML windows-1252, comme les exports BCDI) et du rapport CSV."""
from __future__ import annotations

import csv
import os
import re

from lxml import etree

from . import regles as R

DONNEES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'donnees')
# Structure relevée dans un export BCDI réel (11 691 notices) : plus fiable que la DTD
# officielle mmnbcdi2009, qui refuse par exemple les blocs AUTEURS répétés que BCDI écrit.
DTD_VALIDATION = os.path.join(DONNEES, 'mmnbcdi_reel.dtd')
# Encodage et en-tête des exports BCDI
ENCODAGE = 'windows-1252'
DECLARATION = '<?xml version="1.0" encoding="windows-1252" ?>'

COLONNES_RAPPORT = ['ISBN', 'Source', 'Trouvé via ISBN-10', 'Catégorie', 'Cote', 'Titre',
                    'Collection (série ou éditoriale)', 'Corrigé à la main', 'Points à vérifier']


def arbre_xml(notices, date_saisie=None):
    return R.clean_tree(R.to_xml(notices, date_saisie))


def valider(racine):
    """Renvoie la liste des erreurs de validation DTD (vide si le fichier est valide)."""
    with open(DTD_VALIDATION, 'rb') as fh:
        dtd = etree.DTD(fh)
    if dtd.validate(racine):
        return []
    return [str(e) for e in dtd.error_log.filter_from_errors()]


def octets_bcdi(racine):
    """Le fichier tel que BCDI l'écrit : windows-1252, une balise par ligne sans
    indentation, fins de ligne Windows."""
    corps = etree.tostring(racine, encoding='unicode', pretty_print=True)
    corps = re.sub(r'(?m)^[ \t]+', '', corps).rstrip('\n')
    texte = DECLARATION + '\n' + corps + '\n'
    # un caractère absent de windows-1252 devient une référence numérique (&#...;)
    return texte.replace('\n', '\r\n').encode(ENCODAGE, errors='xmlcharrefreplace')


def ecrire_xml(notices, chemin, date_saisie=None):
    """Écrit le fichier à importer dans BCDI. Renvoie les erreurs DTD éventuelles."""
    racine = arbre_xml(notices, date_saisie)
    erreurs = valider(racine)
    with open(chemin, 'wb') as fh:
        fh.write(octets_bcdi(racine))
    return erreurs


def ecrire_rapport(notices, absents, chemin):
    """Rapport lisible dans Excel ou LibreOffice (séparateur « ; », UTF-8 avec BOM)."""
    with open(chemin, 'w', newline='', encoding='utf-8-sig') as fh:
        w = csv.writer(fh, delimiter=';')
        w.writerow(COLONNES_RAPPORT)
        for n in notices:
            w.writerow([n['isbn'], n.get('src', ''), n.get('via', ''), n['cat'], n['cote'], n['title'],
                        n.get('coll') or '', ', '.join(n.get('corrige', [])), ' ; '.join(n['flags'])])
        for isbn in absents:
            w.writerow([isbn, 'introuvable', '', '', '', '', '', '', 'ISBN absent de la BnF et du Sudoc'])
