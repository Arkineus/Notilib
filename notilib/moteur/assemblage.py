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
from . import versions as V
from .reglages import Reglages, PAR_DEFAUT
from .sources import chiffres, isbn10

NOTILIB = V.NOTILIB
ORDRE_VERSIONS = (NOTILIB,) + V.CATALOGUES + V.COMPLEMENTS

# Champs que la documentaliste peut corriger, dans toutes les versions.
CHAMPS_MODIFIABLES = ('cat', 'cote', 'title', 'edition', 'pubs', 'coll', 'collno', 'issn', 'langs', 'auts',
                      'collation', 'year', 'resume', 'kw', 'descripteurs', 'dewey', 'notes',
                      'auteur_cote', 'titre_cote', 'series', 'typedoc', 'support', 'type_notice',
                      'significatif', 'catalogue', 'temporaire', 'code_barre', 'no_normalise', 'cout',
                      'standard', 'natures', 'types_nature', 'disciplines', 'niveaux', 'publics',
                      'genres', 'centres', 'divers', 'date_per')
# Changer l'un de ces champs fait recalculer la cote (sauf si la cote a été saisie à la main).
CHAMPS_COTE = {'cat', 'dewey', 'auteur_cote', 'titre_cote', 'series', 'collno'}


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
def notice_unimarc(isbn, rec, source, autres, hints, series_cat, rg):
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


def enregistrements(isbn, reponses_isbn):
    """Enregistrements UNIMARC retenus pour un ISBN : {'BnF': rec|None, 'Sudoc': rec|None}."""
    return {s: choisir_enregistrement(isbn, reponses_isbn.get(s)) for s in V.CATALOGUES if s in reponses_isbn}


def versions_du_livre(isbn, reponses_isbn, hints, series_cat, reglages=None):
    """Toutes les versions disponibles d'une notice, Notilib en premier."""
    rg = reglages or PAR_DEFAUT
    recs = enregistrements(isbn, reponses_isbn)
    brutes = {}
    for s, rec in recs.items():
        if rec is not None:
            brutes[s] = V.depuis_unimarc(isbn, rec, s)
            if s == 'BnF':
                brutes[s]['via'] = (reponses_isbn.get('BnF') or {}).get('via', '')
    for s, conv in (('Open Library', V.depuis_openlibrary), ('Google Books', V.depuis_googlebooks)):
        if reponses_isbn.get(s):
            v = conv(isbn, reponses_isbn[s])
            if v:
                brutes[s] = v
    out = {}
    n = V.notilib(isbn, recs, brutes, hints, series_cat, rg, notice_unimarc)
    if n is not None:
        if recs.get('BnF') is not None and n.get('ark'):
            n['via'] = (reponses_isbn.get('BnF') or {}).get('via', '')
        out[NOTILIB] = n
    for s in ORDRE_VERSIONS[1:]:
        if s in brutes:
            out[s] = brutes[s]
    return out


def notice_vide(isbn):
    """Notice à saisir entièrement à la main, pour un livre absent de tous les catalogues."""
    n = V.notice_vide(isbn)
    n.update({'cat': 'R', 'langs': ['Fre'], 'nature': R.NATURE['R'], 'tn': 'Fiction',
              'natures': [R.NATURE['R']], 'types_nature': ['Fiction'],
              'flags': ['notice saisie à la main (livre absent de tous les catalogues)'],
              'src': 'Saisie manuelle'})
    return n


def auteur(nom, fonction='Auteur', collectivite=False):
    """Auteur saisi à la main, au format attendu par l'export."""
    return {'name': nom, 'type': 'Collectivité' if collectivite else 'Personne physique',
            'role': fonction, 'dates': '', 'tag': '700', 'sur': nom.split(',')[0].strip()}


# ------------------------------------------------------------------ corrections manuelles
def _tome(n, corrections):
    """Numéro de tome pour la cote : seulement pour un livre d'une série. Le n° de collection
    ne compte que s'il est celui de la série (fictions, saisie manuelle) : pour un documentaire,
    c'est le numéro dans la collection de l'éditeur (« Découvertes Gallimard 363 »)."""
    if not n.get('series'):
        return ''
    if n.get('coll') == n.get('series') and ('collno' in corrections or n.get('src') == 'Saisie manuelle'):
        return n.get('collno', '')
    return n.get('tome', '')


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
    selon_plan = n.get('src') in (NOTILIB, 'Saisie manuelle')
    if 'cat' in corrections and selon_plan:
        n['nature'] = R.NATURE.get(n['cat'], '')
        n['tn'] = 'Documentaire' if n['cat'] in ('DOC', 'O') else 'Fiction'
        if 'natures' not in corrections:
            n['natures'] = [n['nature']] if n['nature'] else []
        if 'types_nature' not in corrections:
            n['types_nature'] = [n['tn']]
    if selon_plan and (manuelle or CHAMPS_COTE & set(corrections)) and 'cote' not in corrections:
        n['cote'], _ = R.calculer_cote(n['cat'], n.get('dewey', '') if n['cat'] == 'DOC' else '',
                                       n.get('auteur_cote', ''), n.get('titre_cote', ''),
                                       n.get('series', ''), rg, _tome(n, corrections))
    n['corrige'] = sorted(set(corrections) & set(CHAMPS_MODIFIABLES))
    return n


# ------------------------------------------------------------------ un lot entier
def assembler_lot(isbns, reponses, reglages=None, choix=None):
    """Construit les notices à exporter d'un lot.

    `reponses` : {isbn: {source: réponse}} (forme renvoyée par `sources`).
    `choix` : {isbn: {'principale': version de départ, 'corrections': {version: {champ: valeur}}}}.
    Renvoie (notices, isbn_sans_notice).
    """
    rg = reglages or PAR_DEFAUT
    choix = choix or {}
    recs = {i: enregistrements(i, reponses.get(i, {})) for i in isbns}
    hints, series_cat = indices_series(isbns, recs)
    notices, absents = [], []
    for isbn in isbns:
        c = choix.get(isbn, {})
        corr = c.get('corrections') or {}
        vs = versions_du_livre(isbn, reponses.get(isbn, {}), hints, series_cat, rg)
        depart = c.get('principale') or NOTILIB
        n = vs.get(depart) or vs.get(NOTILIB) or next(iter(vs.values()), None)
        if n is None:
            if not (corr.get(NOTILIB) or {}).get('title'):
                absents.append(isbn)
                continue
            n = notice_vide(isbn)
        n = appliquer_corrections(n, corr.get(n['src'] if n['src'] in vs else NOTILIB), rg)
        notices.append(n)
    return notices, absents
