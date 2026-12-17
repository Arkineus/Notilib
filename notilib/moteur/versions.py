"""Les différentes versions d'une notice.

- Les versions « BnF », « Sudoc », « Open Library » et « Google Books » reprennent ce que
  chaque catalogue a renvoyé, converti en champs BCDI sans aucune règle du CDI : titre tel
  quel, indice Dewey complet, pas de cote.
- La version « Notilib » est la proposition du logiciel : elle part de la meilleure notice
  (BnF, sinon Sudoc…), applique le plan de classement (catégorie, cote, titres harmonisés,
  tomaison) et complète les champs vides avec les autres sources.

Toutes les versions ont les mêmes clés (voir `notice_vide`) et s'exportent de la même façon.
"""
from __future__ import annotations

import json
import re

from . import regles as R
from .reglages import PAR_DEFAUT

NOTILIB = 'Notilib'
CATALOGUES = ('BnF', 'Sudoc')            # notices UNIMARC
COMPLEMENTS = ('Open Library', 'Google Books')
LANGUES = {'fr': 'Fre', 'en': 'Eng', 'es': 'Spa', 'de': 'Ger', 'it': 'Ita', 'ja': 'Jpn', 'pt': 'Por',
           'nl': 'Dut', 'ko': 'Kor', 'zh': 'Chi', 'ar': 'Ara', 'la': 'Lat', 'ru': 'Rus'}

# Public visé, UNIMARC 100 $a position 17
PUBLICS = {'a': 'Jeunesse', 'b': 'Petite enfance', 'c': 'Enfant', 'd': 'Jeune adolescent',
           'e': 'Adolescent', 'k': 'Adulte', 'm': 'Adulte'}
# Mentions de forme (608) qui ne sont pas des genres : elles servent déjà à la catégorie
FORMES_GENERIQUES = {'romans', 'roman', 'bandes dessinées', 'bande dessinée', 'mangas', 'manga', 'contes',
                     'théâtre', 'poésie', 'poèmes', 'albums', 'documentaires', 'ouvrages pour la jeunesse',
                     'livres d\'images', 'livres-jeux', 'nouvelles', 'romans graphiques', 'textes',
                     'ouvrages de vulgarisation', 'ouvrages illustrés', 'manuels', 'littérature de jeunesse',
                     'édition commerciale', 'non fiction', 'fiction', 'roman pour la jeunesse'}


def notice_vide(isbn):
    return {
        'isbn': isbn, 'code_barre': isbn, 'cat': '', 'cote': '', 'title': '', 'edition': '', 'pubs': [],
        'coll': None, 'collno': '', 'issn': '', 'langs': [], 'auts': [], 'collation': '', 'year': '',
        'resume': '', 'kw': [], 'descripteurs': [], 'dewey': '', 'dew_src': '', 'nature': '', 'tn': '',
        'natures': [], 'types_nature': [], 'ark': '', 'flags': [], 'series': '', 'typedoc': 'Texte imprimé',
        'support': 'Livre', 'type_notice': 'Notice générale', 'significatif': 'Oui', 'catalogue': 'Oui',
        'temporaire': 'Non', 'no_normalise': '', 'cout': '', 'standard': '', 'notes': '',
        'disciplines': [], 'niveaux': [], 'publics': [], 'genres': [], 'centres': [], 'divers': '',
        'date_per': '', 'auteur_cote': '', 'titre_cote': '', 'src': '', 'liens': [], 'via': '',
    }


def _completer(n, isbn):
    """Ajoute les clés manquantes (notices bâties par `regles.build`)."""
    base = notice_vide(isbn)
    base.update(n)
    if not base['natures'] and base.get('nature'):
        base['natures'] = [base['nature']]
    if not base['types_nature'] and base.get('tn'):
        base['types_nature'] = [base['tn']]
    return base


# ------------------------------------------------------------------ catalogues UNIMARC, sans règles
def _titre_brut(rec):
    f200 = R.fields(rec, '200')
    if not f200:
        return ''
    t = ''
    for code, val in f200[0][2]:
        val = R.norm_txt(val)
        if not val:
            continue
        if code == 'a':
            t += (' ; ' if t else '') + val
        elif code == 'e':
            t += ' : ' + val
        elif code in 'hi':
            t += '. ' + val
        elif code == 'd':
            t += ' = ' + val
    return t


def depuis_unimarc(isbn, rec, source):
    n = notice_vide(isbn)
    f225 = R.fields(rec, '225')
    typedoc, support = R.doc_type(rec)
    n.update({
        'title': _titre_brut(rec), 'auts': R.authors(rec), 'pubs': R.publishers(rec),
        'edition': ''.join(R.sf1(f, 'a') for f in R.fields(rec, '205')), 'year': R.pub_year(rec),
        'collation': R.collation(rec), 'langs': R.langs(rec), 'resume': R.resume(rec),
        'kw': R.keywords(rec), 'typedoc': typedoc, 'support': support, 'src': source,
        'dewey': next((R.sf1(f, 'a').strip() for f in R.fields(rec, '676') if R.sf1(f, 'a').strip()), ''),
    })
    if f225:
        a = R.sf1(f225[0], 'a')
        n['coll'] = (a + ''.join('. ' + i for i in R.sf(f225[0], 'i'))) or None
        n['collno'] = R.sf1(f225[0], 'v')
        n['issn'] = R.sf1(f225[0], 'x')
    if source == 'BnF':
        n['ark'] = rec.get('ark', '').split('/')[-1]
    elif rec.get('ark', '').startswith('sudoc:'):
        n['liens'] = ['https://www.sudoc.fr/' + rec['ark'].split(':', 1)[1]]
    return n


def publics(rec):
    out = []
    for f in R.fields(rec, '100'):
        a = R.raw1(f, 'a')
        for c in a[17:20]:
            p = PUBLICS.get(c)
            if p and p not in out:
                out.append(p)
    return out


def genres(rec):
    out = []
    for f in R.fields(rec, '608'):
        g = R.norm_txt(R.sf1(f, 'a')).rstrip(' .')
        if g and g.lower() not in FORMES_GENERIQUES and not g.lower().startswith('documentaires') and g not in out:
            out.append(g)
    return out


# ------------------------------------------------------------------ Open Library et Google Books
def _nom_inverse(nom):
    """« Philip Pullman » -> « Pullman, Philip » (les deux bases donnent le prénom d'abord)."""
    nom = R.norm_txt(nom)
    if ',' in nom or ' ' not in nom:
        return nom
    prenom, _, fam = nom.rpartition(' ')
    return '%s, %s' % (fam, prenom)


def _auteur(nom):
    inv = _nom_inverse(nom)
    return {'name': inv, 'type': 'Personne physique', 'role': 'Auteur', 'dates': '', 'tag': '700',
            'sur': inv.split(',')[0].strip()}


def _annee(s):
    m = re.search(r'(1[5-9]\d\d|20\d\d)', s or '')
    return m.group(1) if m else ''


def depuis_openlibrary(isbn, reponse):
    try:
        d = json.loads(reponse.get('texte') or '{}').get('ISBN:' + isbn)
    except ValueError:
        d = None
    if not d:
        return None
    n = notice_vide(isbn)
    titre = R.norm_txt(d.get('title', ''))
    if d.get('subtitle'):
        titre += ' : ' + R.norm_txt(d['subtitle'])
    pages = d.get('number_of_pages')
    n.update({
        'title': titre, 'auts': [_auteur(a.get('name', '')) for a in d.get('authors', [])[:6] if a.get('name')],
        'pubs': [p['name'] for p in d.get('publishers', [])[:2] if p.get('name')],
        'year': _annee(d.get('publish_date')), 'collation': ('%d p.' % pages) if pages else '',
        'kw': [s['name'] for s in d.get('subjects', [])[:12] if s.get('name')],
        'src': 'Open Library', 'liens': [d['url']] if d.get('url') else [],
    })
    notes = d.get('notes')
    if isinstance(notes, dict):
        notes = notes.get('value')
    if isinstance(notes, str):
        n['resume'] = R.norm_txt(notes)[:2000]
    return n


def depuis_googlebooks(isbn, reponse):
    try:
        items = json.loads(reponse.get('texte') or '{}').get('items') or []
    except ValueError:
        items = []
    v = None
    for it in items:
        vi = it.get('volumeInfo', {})
        ids = {x.get('identifier') for x in vi.get('industryIdentifiers', [])}
        if isbn in ids or len(items) == 1:
            v = vi
            break
    if not v:
        return None
    n = notice_vide(isbn)
    titre = R.norm_txt(v.get('title', ''))
    if v.get('subtitle'):
        titre += ' : ' + R.norm_txt(v['subtitle'])
    lang = LANGUES.get((v.get('language') or '')[:2])
    n.update({
        'title': titre, 'auts': [_auteur(a) for a in v.get('authors', [])[:6]],
        'pubs': [v['publisher']] if v.get('publisher') else [], 'year': _annee(v.get('publishedDate')),
        'collation': ('%d p.' % v['pageCount']) if v.get('pageCount') else '',
        'resume': R.norm_txt(re.sub(r'<[^>]+>', ' ', v.get('description', '')))[:2000],
        'langs': [lang] if lang else [], 'src': 'Google Books',
        'liens': [v['infoLink']] if v.get('infoLink') else [],
    })
    return n


# ------------------------------------------------------------------ la notice Notilib
CHAMPS_A_COMPLETER = [('resume', 'résumé'), ('collation', 'collation'), ('year', 'date de parution'),
                      ('pubs', 'éditeur'), ('langs', 'langue'), ('kw', 'mots clés'), ('edition', 'mention d\'édition')]


def notilib(isbn, recs, brutes, hints, series_cat, rg, notice_unimarc):
    """Proposition du logiciel. `recs` : enregistrements UNIMARC retenus par source ;
    `brutes` : les autres versions déjà converties ; `notice_unimarc` : fonction qui applique
    le plan de classement à un enregistrement (voir assemblage)."""
    rg = rg or PAR_DEFAUT
    n = None
    for source in rg.ordre_sources:
        if source in CATALOGUES and recs.get(source) is not None:
            n = _completer(notice_unimarc(isbn, recs[source], source, recs, hints, series_cat, rg), isbn)
            if source != rg.ordre_sources[0]:
                n['flags'].insert(0, 'notice absente de la %s, reprise du %s' % (rg.ordre_sources[0], source))
            rec_base = recs[source]
            break
    if n is None:
        # ni BnF ni Sudoc : on part d'Open Library ou de Google Books, cote à vérifier
        autre = next((brutes[s] for s in rg.ordre_sources if s in brutes), None)
        if autre is None:
            return None
        n = dict(autre)
        n['flags'] = ['notice absente de la BnF et du Sudoc, établie d\'après %s (à vérifier)' % autre['src'],
                      'catégorie par défaut : roman (à vérifier)']
        n['cat'] = 'R'
        n['auteur_cote'] = n['auts'][0]['sur'] if n['auts'] else ''
        n['titre_cote'] = n['title']
        n['cote'], _ = R.calculer_cote('R', '', n['auteur_cote'], n['title'], '', rg)
        n['natures'], n['types_nature'] = [R.NATURE['R']], ['Fiction']
        rec_base = None
    n['src'] = NOTILIB
    if not rg.enrichir:
        return n
    if rec_base is not None:
        n['publics'] = n['publics'] or publics(rec_base)
        n['genres'] = n['genres'] or genres(rec_base)
    for champ, libelle in CHAMPS_A_COMPLETER:
        if n.get(champ):
            continue
        for source in rg.ordre_sources:
            v = brutes.get(source)
            if v and v.get(champ):
                n[champ] = v[champ]
                n['flags'].append('%s repris de %s' % (libelle, source))
                break
    return n
