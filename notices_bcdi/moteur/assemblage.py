"""Assemblage des notices d'un lot : choix de la version, apport des autres sources, corrections.

Pour chaque ISBN, le moteur dispose de « versions » : la notice BnF, la notice Sudoc
(et plus tard d'autres sources). Il construit :

- une notice BCDI par version, pour que la documentaliste puisse les comparer ;
- une notice finale, bâtie sur la version principale (BnF par défaut) et complétée
  par les autres (catégorie, Dewey), puis corrigée champ par champ à la main.

Rien ici ne dépend de l'interface : la ligne de commande et les tests s'en servent aussi.
"""
from __future__ import annotations

import collections
import re

from . import regles as R
from .reglages import Reglages, PAR_DEFAUT
from .sources import chiffres, isbn10

LIBELLE_SOURCE = {'BnF': 'BnF', 'Sudoc': 'Sudoc'}

# Champs que la documentaliste peut corriger dans la notice finale.
CHAMPS_MODIFIABLES = ('cat', 'cote', 'title', 'edition', 'pubs', 'coll', 'collno', 'langs', 'auts',
                      'collation', 'year', 'resume', 'kw', 'descripteurs', 'dewey', 'notes',
                      'auteur_cote', 'titre_cote', 'series')
# Changer l'un de ces champs fait recalculer la cote (sauf si la cote a été saisie à la main).
CHAMPS_COTE = {'cat', 'dewey', 'auteur_cote', 'titre_cote', 'series'}


# ------------------------------------------------------------------ choix de l'enregistrement
def choisir_enregistrement(isbn, reponse):
    """Parmi les notices renvoyées pour un ISBN, garde celle dont la zone 010 correspond ;
    préfère une monographie (`am`)."""
    if not reponse or not reponse.get('recs'):
        return None
    voulu = {isbn, isbn10(isbn) or ''}
    meilleur = None
    for rec in reponse['recs']:
        isb = {chiffres(R.sf1(f, 'a')) for f in R.fields(rec, '010')}
        if isb & voulu:
            if meilleur is None or rec.get('ldr', '')[6:8] == 'am':
                meilleur = rec
    return meilleur or reponse['recs'][0]


def _fusion_pour_categorie(bnf, sud):
    """Notice BnF complétée des zones de forme du Sudoc, quand la BnF n'indique pas la forme."""
    rec = {'ark': bnf['ark'], 'ldr': bnf['ldr'], 'f': list(bnf['f'])}
    if sud:
        if not R.fields(bnf, '608'):
            rec['f'] += R.fields(sud, '608')
        lit_b = ''.join(R.raw1(f, 'a')[11:12] for f in R.fields(bnf, '105'))
        if lit_b in ('', '|', ' '):
            rec['f'] = [f for f in rec['f'] if f[0] != '105'] + R.fields(sud, '105')
    return rec


# ------------------------------------------------------------------ statistiques de séries
def indices_series(isbns, versions):
    """Première passe sur le lot : forme la plus fréquente du nom de chaque série,
    catégorie majoritaire de la série, sous-titres répétés d'un tome à l'autre.

    `versions` : {isbn: {'BnF': rec|None, 'Sudoc': rec|None}}.
    """
    stats = collections.defaultdict(lambda: {'forms': collections.Counter(),
                                             'cats': collections.Counter(),
                                             'e': collections.Counter()})
    for isbn in isbns:
        v = versions.get(isbn, {})
        for source in ('BnF', 'Sudoc'):
            rec = v.get(source)
            if rec is None:
                continue
            ser, _num, _ = R.series_info(rec)
            f200 = R.fields(rec, '200')
            A = R.sf1(f200[0], 'a') if f200 else ''
            H = R.sf1(f200[0], 'h') if f200 else ''
            if not ser and H and R.parse_num(H) is not None:
                ser = A
            if ser:
                st = stats[R.skey(ser)]
                st['forms'][ser.rstrip(' .')] += 3 if source == 'BnF' else 1
                c, _ = R.classify(rec, isbn)
                if c and source == 'BnF':
                    st['cats'][c] += 1
                if R.skey(A) == R.skey(ser):
                    for e in R.sf(f200[0], 'e')[:1]:
                        st['e'][R.skey(e)] += 1
            break
    hints = {'canon': {k: v['forms'].most_common(1)[0][0] for k, v in stats.items()},
             'repeated_e': {k + '|' + e for k, v in stats.items() for e, c in v['e'].items() if c >= 2}}
    series_cat = {k: v['cats'].most_common(1)[0][0] for k, v in stats.items() if v['cats']}
    return hints, series_cat


# ------------------------------------------------------------------ une notice
def _notice_depuis(isbn, rec, source, autres, hints, series_cat, rg):
    """Notice BCDI bâtie sur `rec` (version `source`), complétée par les `autres` versions."""
    extra = {}
    sud = autres.get('Sudoc') if source == 'BnF' else None
    if sud is not None:
        cat, _ = R.classify(rec, isbn)
        if cat is None:
            cat2, _ = R.classify(_fusion_pour_categorie(rec, sud), isbn)
            if cat2:
                extra['cat'] = cat2
                extra['cat_why'] = 'catégorie déduite avec la notice Sudoc'
        d = next((x for x in (R.sf1(f, 'a') for f in R.fields(sud, '676'))
                  if re.match(r'^\d{3}', x.strip())), '')
        if d:
            c686 = next((x for x in (R.sf1(f, 'a').strip() for f in R.fields(rec, '686'))
                         if re.match(r'^\d{3}$', x)), '')
            if not c686 or (c686[0] == d.strip()[0] and not c686.startswith('8')):
                extra['dewey'] = d
    ser, _, _ = R.series_info(rec)
    if ser and R.skey(ser) in series_cat:
        extra['series_cat'] = series_cat[R.skey(ser)]
    n = R.build(isbn, rec, extra, hints, rg)
    if extra.get('dewey') and n['dew_src'] == 'Sudoc':
        n['flags'].append('Dewey issue du Sudoc : ' + extra['dewey'])
    n['src'] = source
    n['liens'] = []
    if source == 'Sudoc':
        n['ark'] = ''
        n['liens'].append('https://www.sudoc.fr/' + rec['ark'].split(':', 1)[1])
    return n


def notices_par_version(isbn, versions, hints, series_cat, reglages=None):
    """Une notice BCDI par version disponible, pour l'écran de comparaison."""
    rg = reglages or PAR_DEFAUT
    out = {}
    for source, rec in versions.items():
        if rec is not None:
            out[source] = _notice_depuis(isbn, rec, source, versions, hints, series_cat, rg)
    return out


def notice_finale(isbn, versions, hints, series_cat, reglages=None, principale=None):
    """Notice proposée par défaut : la première version disponible dans l'ordre des réglages
    (ou celle que la documentaliste a choisie), complétée par les autres."""
    rg = reglages or PAR_DEFAUT
    ordre = [principale] if principale else []
    ordre += [s for s in rg.ordre_sources if s not in ordre]
    ordre += [s for s in versions if s not in ordre]
    for source in ordre:
        rec = versions.get(source)
        if rec is not None:
            n = _notice_depuis(isbn, rec, source, versions, hints, series_cat, rg)
            if source != rg.ordre_sources[0] and not principale:
                n['flags'].insert(0, 'notice absente de la %s, reprise du %s' % (rg.ordre_sources[0], source))
            return n
    return None


def notice_vide(isbn):
    """Notice à saisir entièrement à la main, pour un livre absent de tous les catalogues."""
    return {
        'isbn': isbn, 'cat': 'R', 'cote': '', 'title': '', 'edition': '', 'pubs': [], 'coll': None,
        'collno': '', 'issn': '', 'langs': ['Fre'], 'auts': [], 'collation': '', 'year': '',
        'resume': '', 'kw': [], 'dewey': '', 'dew_src': '', 'nature': R.NATURE['R'], 'tn': 'Fiction',
        'ark': '', 'flags': ['notice saisie à la main (livre absent de la BnF et du Sudoc)'],
        'series': '', 'typedoc': 'Texte imprimé', 'support': 'Livre', 'auteur_cote': '',
        'titre_cote': '', 'src': 'Saisie manuelle', 'liens': [], 'via': '',
    }


def auteur(nom, fonction='Auteur', collectivite=False):
    """Auteur saisi à la main, au format attendu par l'export."""
    return {'name': nom, 'type': 'Collectivité' if collectivite else 'Personne physique',
            'role': fonction, 'dates': '', 'tag': '700', 'sur': nom.split(',')[0].strip()}


# ------------------------------------------------------------------ corrections manuelles
def appliquer_corrections(n, corrections, reglages=None):
    """Applique les valeurs saisies à la main. Une valeur corrigée n'est jamais écrasée :
    elle est réappliquée à chaque recalcul. Recalcule la cote si un champ qui la
    détermine a changé et que la cote n'a pas elle-même été saisie."""
    if not corrections:
        return n
    rg = reglages or PAR_DEFAUT
    n = dict(n)
    for champ, valeur in corrections.items():
        if champ in CHAMPS_MODIFIABLES:
            n[champ] = valeur
    manuelle = n.get('src') == 'Saisie manuelle'
    if manuelle:
        if 'series' not in corrections and n.get('coll') and n.get('cat') in ('R', 'VO', 'C', 'P', 'T', 'BD', 'M', 'A'):
            n['series'] = n['coll']
        if 'titre_cote' not in corrections:
            n['titre_cote'] = n.get('title') or ''
        if 'auteur_cote' not in corrections and n.get('auts'):
            n['auteur_cote'] = n['auts'][0].get('sur', '')
    if 'cat' in corrections:
        n['nature'] = R.NATURE.get(n['cat'], '')
        n['tn'] = 'Documentaire' if n['cat'] in ('DOC', 'O') else 'Fiction'
    if (manuelle or CHAMPS_COTE & set(corrections)) and 'cote' not in corrections:
        n['cote'], _ = R.calculer_cote(n['cat'], n.get('dewey', '') if n['cat'] == 'DOC' else '',
                                       n.get('auteur_cote', ''), n.get('titre_cote', ''),
                                       n.get('series', ''), rg)
    n['corrige'] = sorted(set(corrections) & set(CHAMPS_MODIFIABLES))
    return n


# ------------------------------------------------------------------ un lot entier
def assembler_lot(isbns, reponses, reglages=None, choix=None):
    """Construit les notices finales d'un lot.

    `reponses` : {isbn: {'BnF': {'recs': [...], 'via': ...}, 'Sudoc': {'recs': [...]}}}
    (forme renvoyée par `sources.bnf` et `sources.sudoc`).
    `choix` : {isbn: {'principale': 'Sudoc', 'corrections': {...}}} saisis dans l'interface.
    Renvoie (notices, isbn_sans_notice).
    """
    rg = reglages or PAR_DEFAUT
    choix = choix or {}
    versions = {i: {s: choisir_enregistrement(i, r) for s, r in reponses.get(i, {}).items()} for i in isbns}
    hints, series_cat = indices_series(isbns, versions)
    notices, absents = [], []
    for isbn in isbns:
        c = choix.get(isbn, {})
        n = notice_finale(isbn, versions[isbn], hints, series_cat, rg, c.get('principale'))
        if n is None:
            if not (c.get('corrections') or {}).get('title'):
                absents.append(isbn)
                continue
            n = notice_vide(isbn)
        if n['src'] == 'BnF' and reponses.get(isbn):
            n['via'] = (reponses[isbn].get('BnF') or {}).get('via', '')
        n = appliquer_corrections(n, c.get('corrections'), rg)
        notices.append(n)
    return notices, absents
