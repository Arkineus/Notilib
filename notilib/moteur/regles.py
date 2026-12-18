#!/usr/bin/env python3
"""Notice UNIMARC (BnF ou Sudoc) -> notice BCDI MémoNotices, selon le manuel de cotation.

Les règles propres à chaque CDI (préfixes de cote, décimales Dewey, mot devant le
tome...) viennent de `reglages.Reglages` ; les valeurs par défaut reproduisent le
manuel du CDI Juliette Adam (voir docs/manuel_cotation.md).
"""
import re, unicodedata, datetime
from .reglages import Reglages, PAR_DEFAUT, AUTEUR, TITRE, SERIE
from lxml import etree


ROLES = {'070': 'Auteur', '440': 'Illustrateur', '730': 'Traducteur', '690': 'Scénariste',
         '600': 'Photographe', '651': 'Directeur de la publication', '340': 'Éditeur scientifique',
         '080': 'Préfacier', '205': 'Collaborateur', '010': 'Adaptateur', '100': 'Auteur adapté',
         '570': 'Autre', '710': 'Rédacteur', '700': 'Autre', '395': 'Fondateur', '220': 'Compilateur',
         '410': 'Graphiste', '520': 'Parolier', '230': 'Compositeur', '460': 'Interviewé',
         '470': 'Intervieweur', '005': 'Interprète', '550': 'Autre'}

ARTICLES = ("l'", "l’", "d'", "d’")
ARTW = {'le', 'la', 'les', 'un', 'une', 'des', 'de', 'du', 'the', 'a', 'an'}
LOWER_START = {'le', 'la', 'les', 'l', 'un', 'une', 'des', 'de', 'du', 'd', 'et', 'en', 'au', 'aux',
               'pour', 'par', 'sur', 'sous', 'dans', 'avec', 'sans', 'ou', 'comment', 'pourquoi',
               'quand', 'qui', 'que', 'quoi', 'ce', 'ces', 'cette', 'son', 'sa', 'ses', 'leur',
               'leurs', 'mon', 'ma', 'mes', 'notre', 'nos', 'votre', 'vos', 'tout', 'toute', 'tous',
               'toutes', 'à', 'entre', 'vers', 'histoire', 'histoires', 'récit', 'récits', 'roman',
               'nouvelles', 'contes', 'conte', 'chroniques', 'guide', 'mode', 'petit', 'petite',
               'grand', 'grande', 'nouveau', 'nouvelle', 'mémoires', 'journal', 'lettres', 'suivi',
               'précédé', 'texte', 'textes', 'poèmes', 'théâtre', 'comédie', 'drame', 'tragédie',
               'pièce', 'dossier', 'questions', 'une', 'il', 'elle', 'ils', 'elles', 'on', 'je',
               'tu', 'nous', 'vous', 'mais', 'si', 'comme', 'quelques', 'plus', 'moins', 'très'}

def norm_txt(s):
    if s is None:
        return ''
    s = unicodedata.normalize('NFC', s)
    for a, b in {'’': "'", '‘': "'", 'ʼ': "'", '“': '"', '”': '"',
                 '–': '-', '—': '-', '…': '...', ' ': ' ', ' ': ' ',
                 'œ': 'oe', 'Œ': 'Oe', '\u0098': '', '\u009c': ''}.items():
        s = s.replace(a, b)
    # BnF non-sorting markers
    s = re.sub(r'[\u0088\u0089]', '', s)
    return re.sub(r'\s+', ' ', s).strip()

def lettres(s, n=3):
    """Premières lettres significatives (articles en tête ignorés), en majuscules sans accents."""
    s = norm_txt(s)
    s = re.sub(r'^\W+', '', s)
    low = s.lower()
    for a in ARTICLES:
        if low.startswith(a):
            s = s[len(a):]; low = s.lower(); break
    w = s.split(' ', 1)
    if len(w) == 2 and w[0].lower() in ARTW:
        s = w[1]
    s = re.sub(r'^\W+', '', s)
    low = s.lower()
    for a in ARTICLES:
        if low.startswith(a):
            s = s[len(a):]; break
    d = unicodedata.normalize('NFKD', s)
    d = ''.join(ch for ch in d if not unicodedata.combining(ch))
    d = re.sub(r'[^A-Za-z0-9]', '', d).upper()
    return d[:n]


def letters3(s):
    return lettres(s, 3)

def sf(f, code):
    return [norm_txt(b) for a, b in f[2] if a == code]

def sf1(f, code):
    v = sf(f, code)
    return v[0] if v else ''

def raw1(f, code):
    for a, b in f[2]:
        if a == code:
            return b
    return ''

def fields(rec, tag):
    return [f for f in rec['f'] if f[0] == tag]

ROMAN = {'i': 1, 'ii': 2, 'iii': 3, 'iv': 4, 'v': 5, 'vi': 6, 'vii': 7, 'viii': 8, 'ix': 9, 'x': 10,
         'xi': 11, 'xii': 12, 'xiii': 13, 'xiv': 14, 'xv': 15}
WORDNUM = {'un': 1, 'une': 1, 'premier': 1, 'première': 1, 'deux': 2, 'deuxième': 2, 'second': 2,
           'seconde': 2, 'trois': 3, 'troisième': 3, 'quatre': 4, 'quatrième': 4, 'cinq': 5,
           'cinquième': 5, 'six': 6, 'sixième': 6, 'sept': 7, 'septième': 7, 'huit': 8,
           'huitième': 8, 'neuf': 9, 'neuvième': 9, 'dix': 10, 'dixième': 10}

def parse_num(v):
    """Return int (or str like '01-02') from a BnF volume statement, or None."""
    if not v:
        return None
    s = v.lower().strip().strip('.')
    s = re.sub(r'^(tome|t\.|vol\.|volume|livre|épisode|episode|n°|no|cycle|saison|partie|book|chapitre|opus)\s*', '', s)
    m = re.match(r'^(\d+)\s*(?:-|à|et)\s*(\d+)$', s)
    if m:
        return '%02d-%02d' % (int(m.group(1)), int(m.group(2)))
    m = re.match(r'^(\d+)(?:\s|$|[,.:;])', s + ' ')
    if m:
        return int(m.group(1))
    if s in ROMAN:
        return ROMAN[s]
    if s in WORDNUM:
        return WORDNUM[s]
    return None

def fmt_num(n, chiffres=2):
    return n if isinstance(n, str) else '%0*d' % (chiffres, n)

def lower_sub(s):
    """Sous-titre : pas de majuscule après le double-point (sauf nom propre probable)."""
    if not s:
        return s
    w = re.split(r"[\s']", s, maxsplit=1)[0]
    if w.lower() in LOWER_START and s[:1].isupper() and not (len(w) > 1 and w.isupper()):
        return s[0].lower() + s[1:]
    return s

def strip_series_from_title(t, series):
    return t

# ---------------------------------------------------------------- classification
MANGA_PUBS = ('kana', 'ki-oon', 'pika', 'glénat manga', 'kurokawa', 'tonkam', 'akata', 'kazé', 'kaze ',
              'doki-doki', 'soleil manga', 'panini manga', 'mangetsu', 'noeve', 'meian', 'kotoba',
              'nobi nobi', 'vega', 'ototo', 'taifu', 'asuka', 'asian district', 'isan manga', 'komikku',
              'black box', 'sakka', 'kanko', 'crunchyroll', 'delcourt-tonkam', 'ki oon', 'kioon')

def classify(rec, isbn):
    f608 = ' | '.join(' '.join(sf(f, 'a')) for f in fields(rec, '608')).lower()
    c686 = [sf1(f, 'a').strip() for f in fields(rec, '686')]
    lit = ''
    for f in fields(rec, '105'):
        a = raw1(f, 'a')
        if len(a) > 11:
            lit = a[11]
    langs_a, langs_c = [], []
    for f in fields(rec, '101'):
        langs_a += sf(f, 'a'); langs_c += sf(f, 'c')
    d676 = [sf1(f, 'a') for f in fields(rec, '676')]
    dd = d676[0].replace(' ', '') if d676 else ''
    why = []
    form105 = ''
    for f in fields(rec, '105'):
        form105 = raw1(f, 'a')[4:8]
    is_bd = 't' in form105 or 'bandes dessinées' in f608 or 'bande dessinée' in f608 or '805' in c686 or 'mangas' in f608 \
        or 'romans graphiques' in f608 or dd.startswith('741.5')
    if is_bd:
        pubs = ' '.join(sf1(f, 'c') for t in ('214', '210') for f in fields(rec, t)).lower()
        jp = 'jpn' in langs_c or ('jpn' in langs_a and 'fre' in langs_a) or 'mangas' in f608 \
            or any(p in pubs for p in MANGA_PUBS)
        asia = any(l in langs_c for l in ('kor', 'chi'))
        if asia and not jp:
            why.append('manhwa/manhua (%s) rangé avec les mangas' % '/'.join(l for l in langs_c if l in ('kor', 'chi')))
            return 'M', why
        return ('M' if jp else 'BD'), why
    if ('contes' in f608 and 'romans' not in f608) or (dd.startswith('398.2') and lit != 'y'):
        return 'C', why
    if lit == 'b' or 'théâtre' in f608 or '802' in c686 or '822' in c686:
        return 'T', why
    if lit == 'g' or 'poésie' in f608 or '801' in c686 or '821' in c686:
        return 'P', why
    if 'albums' in f608 or 'livres d\'images' in f608 or 'livres-jeux' in f608:
        return 'A', why
    if lit in ('a', 'f', 'd') or 'romans' in f608 or 'roman ' in f608 or 'nouvelles' in f608 \
            or 'récits personnels' in f608 or 'autobiograph' in f608:
        return 'R', why
    if d676 and dd.startswith('8') and lit != 'y' and 'documentaires' not in f608:
        return None, ['catégorie indéterminable (Dewey 8xx sans indication de forme)']
    LITC = ('80', '82', '83', '801', '802', '803', '805', '809', '821', '822', '823')
    if c686 and c686[0] in ('823', '83') and lit != 'y':
        return 'R', why
    if any(w in f608 for w in ('manuels', 'dictionnaires', 'atlas', 'encyclopédies', 'guides', 'ouvrages de référence')):
        return 'DOC', why
    if lit == 'y' or 'documentaires' in f608 or d676 or (c686 and c686[0] not in LITC):
        return 'DOC', why
    if c686 and c686[0] in ('803', '809'):
        why.append('genre déduit du cadre de classement BnF seul')
        return 'R', why
    return None, ['catégorie indéterminable']

# ---------------------------------------------------------------- dewey
def dewey2(raw, decimales=2):
    if not raw:
        return ''
    s = re.sub(r'\(.*?\)', '', raw).replace(' ', '').strip()
    m = re.match(r'^(\d{3})(?:\.(\d+))?', s)
    if not m:
        return ''
    base, dec = m.group(1), (m.group(2) or '')[:decimales].rstrip('0')
    return base + ('.' + dec if dec else '')

# ---------------------------------------------------------------- authors
def authors(rec):
    out = []
    for tag in ('700', '701', '710', '711', '712', '702'):
        for f in fields(rec, tag):
            a = sf1(f, 'a')
            if not a:
                continue
            if tag.startswith('71'):
                name = a + ''.join('. ' + b for b in sf(f, 'b'))
                typ = 'Collectivité'
            else:
                b = sf1(f, 'b')
                name = a + (', ' + b if b else '')
                typ = 'Personne physique'
            role = ROLES.get(sf1(f, '4'), 'Autre') if sf1(f, '4') else ('Auteur' if tag in ('700', '701', '710', '711') else 'Autre')
            if role == 'Autre' and tag in ('700', '701', '710', '711'):
                role = 'Auteur'
            dates = sf1(f, 'f')
            out.append({'name': name, 'type': typ, 'role': role, 'dates': dates, 'tag': tag, 'sur': a})
    seen, res = set(), []
    for x in out:
        k = (x['name'], x['role'])
        if k in seen:
            continue
        seen.add(k); res.append(x)
    return res[:6]

def main_author(auts):
    for x in auts:
        if x['tag'] in ('700', '701', '710', '711', '712'):
            return x
    for x in auts:
        if x['role'] in ('Auteur', 'Scénariste'):
            return x
    return None

# ---------------------------------------------------------------- title & series
def series_info(rec):
    for f in fields(rec, '461'):
        t = sf(f, 't')
        if t:
            return t[0].rstrip(' .'), parse_num(sf1(f, 'v')), sf1(f, 'v')
    return None, None, ''

def skey(s):
    d = unicodedata.normalize('NFKD', s or '')
    return re.sub(r'[^a-z0-9]', '', ''.join(c for c in d if not unicodedata.combining(c)).lower())

def build_title(rec, cat, hints=None, reglages=None):
    hints = hints or {}
    rg = reglages or PAR_DEFAUT
    def fmt_num(n):
        return globals()['fmt_num'](n, rg.chiffres_tome)
    f200 = fields(rec, '200')[0]
    subs = [(a, norm_txt(b)) for a, b in f200[2] if a in 'acdehi']
    A = [b for a, b in subs if a == 'a']
    E = [b for a, b in subs if a == 'e']
    H = [b for a, b in subs if a == 'h']
    I = [b for a, b in subs if a == 'i']
    D = [b for a, b in subs if a == 'd']
    C = [b for a, b in subs if a == 'c']
    series, num, rawv = series_info(rec)
    flags = []
    if series and num is None:
        for f in fields(rec, '225'):
            if sf1(f, 'a').lower().rstrip(' .') == series.lower() and sf1(f, 'v'):
                num = parse_num(sf1(f, 'v')); rawv = sf1(f, 'v')
                break
    # numbering & part title from 200 $h/$i
    hnum = parse_num(H[0]) if H else None
    inum = parse_num(I[0]) if I else None
    part = None
    if H and hnum is None and I and inum is not None:   # BnF inversion $h/$i
        hnum, part = inum, H[0]
    elif I:
        part = I[0]
    elif H and hnum is None:
        part = H[0]
    if num is None:
        num = hnum
    if part:
        part = part[:1].upper() + part[1:]
    mot = rg.mot_tome(cat)
    ps, pt = rg.ponctuation('ponct_serie'), rg.ponctuation('ponct_tome')
    def tome(n):
        return (mot + ' ' if mot else '') + fmt_num(n)
    def avec_serie(ser, reste, dep):
        # « Titre de la série » (si réglé ainsi) + ponct. + « Mot du tome n° » + ponct. + « Titre du tome »
        if not rg.titre_serie and dep:
            return reste + pt + dep
        return ser + ps + reste + (pt + dep if dep else '')
    title_a = A[0] if A else ''
    sub = ' : '.join(lower_sub(e) for e in E)
    if series and num is None and rawv:
        flags.append('numéro de série non numérique : ' + rawv)
    if series is None and H and hnum is not None:
        series = title_a
    if series and skey(series) in hints.get('canon', {}):
        canon = hints['canon'][skey(series)]
        if skey(title_a) == skey(series):
            title_a = canon
        series = canon
    if part and series and skey(part).startswith(skey(series)) and skey(part) != skey(series):
        part = re.sub(r'^.*' + re.escape(series.split()[-1]) + r'\.\s*', '', part) if series.split() else part
    if series and num is not None:
        same = skey(title_a) == skey(series)
        if same or not title_a:
            dep = part or ''
            rep = skey(series) + '|' + skey(E[0]) in hints.get('repeated_e', set()) if E else False
            if sub and not part and not rep:
                dep = E[0][:1].upper() + E[0][1:] + ''.join(' : ' + lower_sub(e) for e in E[1:])
                ser_txt = series
            elif sub and not part:
                dep = ''   # le sous-titre appartient au titre commun
                ser_txt = series + ' : ' + sub
            else:
                ser_txt = series
                if sub:
                    dep = (dep + ' : ' + sub) if dep else ''
            t = avec_serie(ser_txt, tome(num), dep)
        else:
            dep = title_a + (' : ' + sub if sub else '')
            if part:
                dep += '. ' + part
            t = avec_serie(series, tome(num), dep)
    else:
        if series and num is None and cat in ('R', 'BD', 'M', 'C', 'T', 'P', 'A', 'VO'):
            flags.append('série sans numéro de tome')
        t = ' ; '.join(A[:1] + C) if C else title_a
        if len(A) > 1:
            t = ' ; '.join(A)
        if sub:
            t += ' : ' + sub
        if H and hnum is not None and not series:
            t += ps + tome(hnum)
            if part:
                t += pt + part
        elif part:
            t += '. ' + part
    if D:
        t += ' = ' + ' = '.join(D)
    t = re.sub(r'\s+', ' ', t).strip()
    t = re.sub(r'\.\.+', '.', t)
    t = re.sub(r'([!?])\. ', r'\1 ', t)
    t = re.sub(r'([!?.]), ', r'\1 ', t)
    t = re.sub(r'\. : ', ' : ', t)
    t = re.sub(r'(?<!\.)\.$', '', t)
    return t, series, num, flags

# ---------------------------------------------------------------- collection
def edit_collection(rec, series):
    for f in fields(rec, '225'):
        a = sf1(f, 'a')
        if not a or (series and a.lower().rstrip(' .') == series.lower()):
            continue
        name = a + ''.join('. ' + i for i in sf(f, 'i'))
        issn = sf1(f, 'x')
        if not issn:
            for g in fields(rec, '410'):
                if sf1(g, 'x'):
                    issn = sf1(g, 'x'); break
        return name, sf1(f, 'v'), issn
    return None, '', ''

def publishers(rec):
    pubs = []
    for tag in ('214', '210'):
        for f in fields(rec, tag):
            if tag == '214' and f[1][1:2] not in ('0', ' '):
                continue
            for c in sf(f, 'c'):
                c = c.strip('[] ')
                if c and c not in pubs:
                    pubs.append(c)
        if pubs:
            break
    return pubs[:2]

def pub_year(rec):
    for tag in ('214', '210'):
        for f in fields(rec, tag):
            for d in sf(f, 'd'):
                m = re.search(r'(1[5-9]\d\d|20\d\d)', d)
                if m:
                    return m.group(1)
    for f in fields(rec, '100'):
        a = raw1(f, 'a')
        if len(a) >= 13 and a[9:13].isdigit():
            return a[9:13]
    return ''

def collation(rec):
    for f in fields(rec, '215'):
        s = ''
        for a, b in f[2]:
            b = norm_txt(b)
            if a == 'a': s += (', ' if s else '') + b
            elif a == 'c': s += ' : ' + b
            elif a == 'd': s += ' ; ' + b
            elif a == 'e': s += ' + ' + b
        return s
    return ''

def keywords(rec):
    kw = []
    for tag in ('600', '601', '602', '605', '606', '607'):
        for f in fields(rec, tag):
            a = sf1(f, 'a')
            if tag == '600' and sf1(f, 'b'):
                a = a + ', ' + sf1(f, 'b')
            if a and a not in kw:
                kw.append(a)
    return kw

def langs(rec):
    out = []
    for f in fields(rec, '101'):
        for a in sf(f, 'a'):
            v = a.capitalize()
            if v not in out:
                out.append(v)
    return out

def resume(rec):
    for f in fields(rec, '330'):
        a = sf1(f, 'a')
        if a:
            return a[:2000]
    return ''

NATURE = {'R': 'Roman', 'VO': 'Roman', 'C': 'Conte, fable', 'P': 'Poésie', 'T': 'Théâtre',
          'BD': 'Bande dessinée', 'M': 'Manga', 'A': 'Album', 'DOC': 'Documentaire', 'O': 'Documentaire'}

# ---------------------------------------------------------------- one notice
def num_cote(v):
    """Numéro de tome tel qu'il s'écrit dans une cote : sans zéros devant (« 01 » -> « 1 »)."""
    return re.sub(r'(?<!\d)0+(?=\d)', '', str(v or '').strip())


def titre_brut(rec):
    """Titre propre tel que la notice le donne (zone 200), sans recomposition."""
    f200 = fields(rec, '200')
    if not f200:
        return ''
    t = ''
    for code, val in f200[0][2]:
        val = norm_txt(val)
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


def calculer_cote(cat, dewey='', auteur='', titre='', serie='', reglages=None, tome=''):
    """Cote d'un livre selon les réglages du CDI.

    Séparée de `build` pour que l'interface la recalcule dès que la documentaliste
    change la catégorie, l'auteur principal, le titre ou l'indice Dewey.
    `tome` : numéro du livre dans sa série, ajouté à la fin si le CDI l'a demandé
    pour cette catégorie (« BD DRO 1 »).
    Renvoie (cote, remarques).
    """
    rg = reglages or PAR_DEFAUT
    remarques = []
    n = rg.nb_lettres
    origine = rg.lettres_depuis.get(cat, AUTEUR)
    if origine == SERIE:
        l3 = lettres(serie or titre, n)
    elif origine == TITRE:
        l3 = lettres(titre, n)
    else:
        l3 = lettres(auteur, n) if auteur else ''
        if not l3:
            l3 = lettres(titre, n)
            remarques.append('pas d\'auteur principal : lettres du titre')
    if cat == 'DOC':
        prefix = rg.prefixes.get('DOC') or dewey
    else:
        prefix = rg.prefixes.get(cat, cat)
    cote = (prefix + ' ' + l3).strip() if prefix else l3
    if cat == 'DOC' and not dewey and rg.marque_sans_dewey:
        cote = rg.marque_sans_dewey + ' ' + cote
    if tome not in (None, '') and rg.tome_en_cote(cat):
        cote = (cote + ' ' + num_cote(tome)).strip()
    return cote, remarques


def build(isbn, rec, extra=None, hints=None, reglages=None):
    rg = reglages or PAR_DEFAUT
    extra = extra or {}
    flags = []
    cat, why = classify(rec, isbn)
    if extra.get('cat'):
        cat = extra['cat']; why = [extra.get('cat_why', '')]
    flags += [w for w in why if w]
    f200 = fields(rec, '200')[0]
    ttxt = ' '.join(sf(f200, 'a') + sf(f200, 'e')).lower()
    has676 = bool(fields(rec, '676'))
    d0 = sf1(fields(rec, '676')[0], 'a').replace(' ', '') if has676 else ''
    if re.search(r'\bcontes?\b', ttxt) and (cat in ('R', None) or (cat == 'DOC' and (not has676 or d0.startswith('398.2')))):
        if cat != 'R':
            flags.append('classé en contes d\'après le titre')
        cat = 'C'
        flags[:] = [f for f in flags if not f.startswith('catégorie')]
    if cat is None:
        cat = 'R'
        flags.append('catégorie par défaut : roman (à vérifier)')
    L = langs(rec)
    auts = authors(rec)
    ma = main_author(auts)
    if extra.get('series_cat') and extra['series_cat'] != cat and cat in ('R', 'BD', 'M', None, 'DOC') and extra['series_cat'] in ('BD', 'M', 'R'):
        flags[:] = [f for f in flags if not f.startswith('catégorie')]
        flags.append('catégorie alignée sur les autres tomes de la série (%s)' % extra['series_cat'])
        cat = extra['series_cat']
    title, series, num, tflags = build_title(rec, cat, hints, rg)
    flags += tflags
    if rg.titrage == 'source':
        title = titre_brut(rec) or title
    dec = rg.decimales_dewey
    d676 = [sf1(f, 'a') for f in fields(rec, '676')]
    dew = dewey2(d676[0], dec) if d676 else ''
    dew_src = 'BnF' if dew else ''
    if cat == 'DOC' and not dew and extra.get('dewey'):
        dew, dew_src = dewey2(extra['dewey'], dec), 'Sudoc'
    if cat == 'DOC' and not dew:
        c686 = [sf1(f, 'a').strip() for f in fields(rec, '686')]
        c = next((x for x in c686 if re.match(r'^\d{3}$', x) and x[0] != '8'), '')
        flags.append('Dewey absente : cote à compléter' + (' (cadre de classement BnF : %s)' % c if c else ''))
    if cat == 'DOC' and rg.dewey_orientation and dew.startswith(rg.dewey_orientation):
        cat = 'O'
    fiction = cat in ('R', 'C', 'P', 'T', 'BD', 'M', 'A')
    if rg.cote_vo and cat in ('R', 'C', 'P', 'T') and L and 'Fre' not in L:
        cat = 'VO'
    titre_a = sf1(f200, 'a')
    tome_c = fmt_num(num, rg.chiffres_tome) if series and num is not None else ''
    cote, rq = calculer_cote(cat, dew if cat == 'DOC' else '', ma['sur'] if ma else '', titre_a, series or '', rg,
                             tome_c)
    flags += rq
    if fiction:
        coll, collno, issn = (series, fmt_num(num, rg.chiffres_tome) if num is not None else '', '') if series else (None, '', '')
    else:
        coll, collno, issn = edit_collection(rec, series)
    pubs = publishers(rec)
    ed = ''.join(sf1(f, 'a') for f in fields(rec, '205'))
    ark = rec.get('ark', '').split('/')[-1]
    n = {
        'isbn': isbn, 'cat': cat, 'cote': cote, 'title': title, 'edition': ed, 'pubs': pubs,
        'coll': coll, 'collno': collno, 'issn': issn, 'langs': L, 'auts': auts,
        'collation': collation(rec), 'year': pub_year(rec), 'resume': resume(rec),
        'kw': keywords(rec), 'dewey': dew if cat in ('DOC', 'O') else '', 'dew_src': dew_src,
        'nature': NATURE.get(cat, ''), 'tn': 'Fiction' if fiction or cat == 'VO' else 'Documentaire',
        'ark': ark, 'flags': flags, 'series': series or '',
        'typedoc': doc_type(rec)[0], 'support': doc_type(rec)[1],
        # éléments qui servent à recalculer la cote dans l'interface
        'auteur_cote': ma['sur'] if ma else '', 'titre_cote': titre_a,
        'tome': tome_c,   # numéro dans la série (vide hors série), pour le n° de tome en fin de cote
    }
    return n

# ---------------------------------------------------------------- XML
def E(parent, tag, text=None):
    el = etree.SubElement(parent, tag)
    if text is not None:
        el.text = text
    return el

def multi(vals):
    return ' / '.join(vals) + ' /' if vals else ''

def doc_type(rec):
    gmd = ''
    for f in fields(rec, '200'):
        gmd = sf1(f, 'b').lower()
    ldr = rec.get('ldr', '')
    if 'multisupport' in gmd or ldr[6:7] == 'm':
        return 'Document multisupport', 'Multisupport'
    if 'cartographique' in gmd or ldr[6:7] == 'e':
        return 'Document cartographique', 'Livre'
    return 'Texte imprimé', 'Livre'

# Anciennes valeurs de Notilib -> valeurs des listes BCDI (relevées dans un export réel).
VALEURS_BCDI = {
    'Document multi-support': 'Document multisupport', 'Multi-support': 'Multisupport',
    'Partition': 'Partition musicale',
}


def valeur_bcdi(v):
    return VALEURS_BCDI.get(v, v)


def langue_bcdi(langs):
    """BCDI écrit les codes de langue en minuscules, collés à la barre : « fre/eng/ »."""
    codes = [l.strip().lower() for l in langs if l and l.strip()]
    return ''.join(c + '/' for c in codes)


def fin_de_liste(v):
    """Champ liste à une seule valeur (ISBN_N, DIVERS_N) : BCDI termine la valeur par « / »."""
    v = (v or "").strip()
    if not v or v.endswith('/'):
        return v
    return v + ' /'


def bloc_auteur(parent, a):
    A = E(parent, 'AUTEURS')
    E(A, 'AUTEUR_A', a['name'])
    m = re.match(r'^(\d{4})', a.get('dates') or '')
    if m:
        E(A, 'DATE_DE_NAISSANCE_A', m.group(1))
    m = re.match(r'^\d{4}-(\d{4})$', a.get('dates') or '')
    if m:
        E(A, 'DATE_DE_DECES_A', m.group(1))
    E(A, 'TYPE_AUTEUR_A', a.get('type') or 'Personne physique')
    return A


def _liste(n, cle, ancienne=None):
    v = n.get(cle)
    if v:
        return list(v)
    if ancienne and n.get(ancienne):
        return [n[ancienne]]
    return []


def to_xml(notices, date_saisie=None):
    """Notices -> arbre MémoNotices, dans l'ordre où BCDI écrit ses propres exports
    (voir docs/format_memonotices.md et donnees/mmnbcdi_reel.dtd)."""
    date_saisie = date_saisie or datetime.date.today().strftime("%d/%m/%Y")
    root = etree.Element('MEMO_NOTICES')
    for n in notices:
        g_ = n.get
        ns = E(root, 'NOTICES')
        g = E(ns, 'NOTICE_GENERALE')
        E(g, 'TYPE_DOC_N', valeur_bcdi(g_('typedoc') or 'Texte imprimé'))
        if g_('cote'):
            E(g, 'COTE_N', n['cote'])
        if g_('edition'):
            E(g, 'EDITION_N', n['edition'])
        E(g, 'ISBN_N', fin_de_liste(n['isbn']))
        pubs = g_('pubs') or []
        if pubs:
            E(g, 'EDITEURS_N', multi(pubs))
            # un bloc EDITEURS complet par éditeur, dans l'ordre de EDITEURS_N
            for p in pubs:
                ed = E(g, 'EDITEURS'); E(ed, 'EDITEUR_E', p)
        if g_('no_normalise'):
            E(g, 'NO_NORMALISE_N', n['no_normalise'])
        code_barre = g_('code_barre', n['isbn'])
        if code_barre:
            E(g, 'CODE_BARRE_N', code_barre)
        if g_('coll'):
            if g_('issn'):
                E(g, 'ISSN_N', n['issn'])
            E(g, 'COLLECTION_N', n['coll'])
            c = E(g, 'COLLECTIONS'); E(c, 'COLLECTION_C', n['coll'])
            if g_('issn'):
                E(c, 'ISSN_C_C', n['issn'])
            E(c, 'SUPPORT_C_C', 'Livre'); E(c, 'TYPE_C_C', 'Collection de livre')
            if g_('collno'):
                E(g, 'NO_COLLECTION_N', n['collno'])
        if g_('cout'):
            E(g, 'COUT_N', n['cout'])
        E(g, 'TYPE_NOTICE_N', g_('type_notice') or 'Notice générale')
        E(g, 'SUPPORT_N', valeur_bcdi(g_('support') or 'Livre'))
        if g_('standard'):
            E(g, 'STANDARD_N', n['standard'])
        if g_('langs'):
            E(g, 'LANGUE_N', langue_bcdi(n['langs'][:5]))
        E(g, 'TITRE_N', n['title'])
        E(g, 'SIGNIFICATIF_N', g_('significatif') or 'Oui')
        E(g, 'CATALOGUE_N', g_('catalogue') or 'Oui')
        E(g, 'TITRE_NG_N', n['title'])
        auts = g_('auts') or []
        if auts:
            E(g, 'AUTEURS_N', multi([a['name'] for a in auts]))
            # un bloc AUTEURS complet par auteur, dans l'ordre de AUTEURS_N :
            # avec un seul bloc, BCDI refuse la notice
            for a in auts:
                bloc_auteur(g, a)
            E(g, 'FONCTIONS_N', multi([a.get('role') or 'Auteur' for a in auts]))
        if g_('collation'):
            E(g, 'COLLATION_N', n['collation'])
        if g_('notes'):
            E(g, 'NOTES_N', n['notes'])
        if g_('ark'):
            E(g, 'IDENTITE_N', 'BNF-' + n['ark'])
        if g_('year'):
            E(g, 'DATE_PARUTION_N', n['year'])
        E(g, 'DATE_SAISIE_N', date_saisie)
        # la DTD n'accepte qu'un lien : celui de la BnF en priorité
        liens = (['https://catalogue.bnf.fr/ark:/12148/' + n['ark']] if g_('ark') else []) + list(g_('liens') or [])
        if liens:
            E(g, 'LIEN_N', liens[0])
        E(g, 'TEMPORAIRE_N', g_('temporaire') or 'Non')
        if g_('resume'):
            E(g, 'RESUME_N', n['resume'])
        if g_('descripteurs'):
            E(g, 'DESCRIPTEURS_N', multi(n['descripteurs']))
        if g_('kw'):
            E(g, 'MOTS_CLES_N', multi(n['kw'][:12]))
        if g_('dewey'):
            E(g, 'INDICES_N', n['dewey'] + ' /')
        for cle, balise in (('centres', 'CENTRE_DINTERET_N'), ('disciplines', 'DISCIPLINES_N')):
            if g_(cle):
                E(g, balise, multi(n[cle]))
        natures = _liste(n, 'natures', 'nature')
        if natures:
            E(g, 'NATURES_N', multi(natures))
        for cle, balise in (('niveaux', 'NIVEAUX_N'), ('publics', 'PUBLICS_N'), ('genres', 'GENRES_N')):
            if g_(cle):
                E(g, balise, multi(n[cle]))
        if g_('divers'):
            E(g, 'DIVERS_N', fin_de_liste(n['divers']))
        if g_('date_per'):
            E(g, 'DATE_PEREMPTION_N', n['date_per'])
        tn = _liste(n, 'types_nature', 'tn')
        if tn:
            E(g, 'TYPES_NATURE_N', multi(tn))
    return root

def clean_tree(root):
    for el in root.iter():
        if el.text:
            el.text = norm_txt(el.text)
    return root


def titre_serie_exemple(rg, cat, serie, num, titre_tome):
    """Titre d'un tome composé selon les réglages (aperçu de l'écran Réglages)."""
    rec = {'ark': '', 'f': [['200', '1 ', [['a', titre_tome or serie]]],
                            ['461', ' 0', [['t', serie], ['v', str(num)]]]]}
    return build_title(rec, cat, None, rg)[0]
