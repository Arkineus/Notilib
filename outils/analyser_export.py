"""Analyse un export MémoNotices écrit par BCDI, pour vérifier que Notilib suit la même structure.

    python outils/analyser_export.py export_bcdi.xml [rapport.txt]

Affiche :
- la validation contre notilib/donnees/mmnbcdi_reel.dtd (0 erreur attendu) ;
- pour chaque bloc, les éléments rencontrés, leur fréquence et leur répétition maximale ;
- les ordres d'éléments qui contredisent la DTD ;
- la correspondance entre AUTEURS_N / EDITEURS_N et les blocs AUTEURS / EDITEURS ;
- les valeurs des champs à liste fermée (support, type de document...).

L'export n'est jamais modifié ni copié : il peut contenir des données propres au CDI.
"""
import collections
import os
import re
import sys

from lxml import etree

ICI = os.path.dirname(os.path.abspath(__file__))
DTD = os.path.join(ICI, '..', 'notilib', 'donnees', 'mmnbcdi_reel.dtd')
LISTES_FERMEES = ('TYPE_DOC_N', 'SUPPORT_N', 'TYPE_NOTICE_N', 'TYPE_AUTEUR_A', 'TYPES_NATURE_N',
                  'STATUT_X', 'SERIE_X', 'TYPE_C_C', 'SUPPORT_C_C', 'PERIODICITE_C', 'SIGNIFICATIF_N',
                  'CATALOGUE_N', 'TEMPORAIRE_N')


def valeurs(texte):
    return [v.strip() for v in (texte or '').split(' /') if v.strip()]


def ordre_dtd(dtd_texte, element):
    m = re.search(r'<!ELEMENT ' + element + r' \(([^>]*)\)>', dtd_texte)
    if not m:
        return []
    return [t for t in re.findall(r'[A-Z][A-Z0-9_]+', m.group(1))]


def analyser(chemin, sortie=print):
    racine = etree.parse(chemin).getroot()
    with open(DTD, 'rb') as fh:
        dtd_octets = fh.read()
    dtd = etree.DTD(open(DTD, 'rb'))
    ok = dtd.validate(racine)
    nb = sum(1 for _ in racine.iter('NOTICE_GENERALE', 'NOTICE_PARTIE'))
    sortie('%d notices (générales et de partie, y compris générales incluses dans une partie)' % nb)
    sortie('Validation contre mmnbcdi_reel.dtd : %s' % ('aucune erreur' if ok else '%d erreurs' % len(dtd.error_log)))
    erreurs = collections.Counter(re.sub(r'line \d+', '', e.message)[:160] for e in dtd.error_log)
    for msg, n in erreurs.most_common(15):
        sortie('  %6d  %s' % (n, msg))

    presence = collections.defaultdict(collections.Counter)
    maximum = collections.defaultdict(collections.Counter)
    for el in racine.iter():
        if not isinstance(el.tag, str) or len(el) == 0:
            continue
        compte = collections.Counter(c.tag for c in el)
        for t, n in compte.items():
            presence[el.tag][t] += 1
            maximum[el.tag][t] = max(maximum[el.tag][t], n)
    texte_dtd = dtd_octets.decode('utf-8')
    for parent in presence:
        sortie('\n## %s' % parent)
        ordre = ordre_dtd(texte_dtd, parent)
        for t, n in sorted(presence[parent].items(), key=lambda x: (ordre.index(x[0]) if x[0] in ordre else 999)):
            sortie('  %-22s présent %6d fois, au plus %d par bloc' % (t, n, maximum[parent][t]))

    sortie('\n## Blocs répétés et listes « _N »')
    bilan = collections.Counter()
    for g in racine.iter('NOTICE_GENERALE', 'NOTICE_PARTIE'):
        for bloc, liste, nom in (('AUTEURS', 'AUTEURS_N', 'AUTEUR_A'), ('EDITEURS', 'EDITEURS_N', 'EDITEUR_E')):
            noms = [b.findtext(nom) for b in g.findall(bloc)]
            attendu = valeurs(g.findtext(liste))
            if not noms and not attendu:
                continue
            bilan[(bloc, len(noms))] += 1
            bilan[(bloc, 'identique à ' + liste if [n.strip() for n in noms] == attendu else 'différent')] += 1
    for k in sorted(bilan, key=str):
        sortie('  %-50s %6d' % (' '.join(map(str, k)), bilan[k]))

    sortie('\n## Valeurs des listes fermées')
    for balise in LISTES_FERMEES:
        c = collections.Counter(e.text for e in racine.iter(balise))
        if c:
            sortie('  %s : %s' % (balise, ', '.join('%s (%d)' % kv for kv in c.most_common())))
    return ok


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    if len(sys.argv) > 2:
        with open(sys.argv[2], 'w', encoding='utf-8') as fh:
            analyser(sys.argv[1], lambda s: print(s, file=fh))
    else:
        analyser(sys.argv[1])
