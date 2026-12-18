"""Interrogation des sources : BnF (SRU), Sudoc (Abes), Open Library, Google Books, Motbis (Réseau Canopé).

Seules des sources ouvertes et gratuites sont utilisées. Les réponses HTTP sont
gardées en cache (dans le chantier ou dans un dossier), ce qui permet de reprendre
un lot sans tout retélécharger.
"""
import hashlib, html, json, os, re, sys, time, unicodedata
import urllib.request, urllib.parse, urllib.error
from lxml import etree

UA = 'Notilib/0.1.2 (logiciel libre de catalogage pour CDI; +https://github.com/Arkineus/notilib)'
DOMAINES = {
    'bnf': 'catalogue.bnf.fr',
    'sudoc': 'www.sudoc.fr',
    'motbis': 'www.reseau-canope.fr',
    'openlibrary': 'openlibrary.org',
    'googlebooks': 'www.googleapis.com',
}
# délai minimal entre deux appels au même site (conditions d'usage de chaque service)
DELAI = {'catalogue.bnf.fr': 1.0, 'www.sudoc.fr': 1.0, 'www.reseau-canope.fr': 0.4,
         'openlibrary.org': 1.0, 'www.googleapis.com': 0.5}


class Absent(Exception):
    """Réponse absente du cache en mode hors ligne."""


class Bloque(Exception):
    """Le domaine n'est pas joignable (réseau non autorisé)."""


class CacheDossier:
    """Cache simple : un fichier texte par adresse dans un dossier."""

    def __init__(self, dossier):
        self.dossier = dossier
        os.makedirs(dossier, exist_ok=True)

    def _chemin(self, url):
        return os.path.join(self.dossier, hashlib.sha1(url.encode()).hexdigest() + '.txt')

    def lire(self, url):
        p = self._chemin(url)
        if not os.path.exists(p):
            return None
        with open(p, encoding='utf-8') as fh:
            head, _, body = fh.read().partition('\n')
        return int(head.split(' ', 1)[0]), body

    def ecrire(self, url, statut, body):
        with open(self._chemin(url), 'w', encoding='utf-8') as fh:
            fh.write('%d %s\n' % (statut, url) + body)


class Client:
    """Client HTTP poli : délai entre deux appels au même site, reprise sur erreur 429, cache.

    `cache` est un objet qui a `lire(url)` -> (statut, texte) ou None, et
    `ecrire(url, statut, texte)` : un `CacheDossier` ou la base d'un chantier.
    """

    def __init__(self, cache=None, hors_ligne=False):
        if isinstance(cache, str):
            cache = CacheDossier(cache)
        self.cache = cache
        self.hors_ligne = hors_ligne
        self.manquantes = []
        self.bloques = set()
        self._dernier = {}

    def get(self, url):
        """Renvoie (statut, texte). 404 est une réponse normale (rien trouvé)."""
        if self.cache is not None:
            deja = self.cache.lire(url)
            if deja is not None:
                return deja
        if self.hors_ligne:
            self.manquantes.append(url)
            raise Absent(url)
        host = urllib.parse.urlparse(url).hostname
        if host in self.bloques:
            raise Bloque(host)
        attente = DELAI.get(host, 0.5) - (time.time() - self._dernier.get(host, 0))
        if attente > 0:
            time.sleep(attente)
        statut, body = None, ''
        for essai in range(5):
            try:
                req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'fr'})
                with urllib.request.urlopen(req, timeout=40) as r:
                    statut, body = r.status, r.read().decode('utf-8', 'replace')
                break
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503, 504) and essai < 4:
                    time.sleep(3 * (essai + 1))
                    continue
                body = e.read().decode('utf-8', 'replace') if e.fp else ''
                if e.code in (403, 407) and any(m in body.lower() for m in
                                                ('proxy', 'egress', 'allowlist', 'not allowed', 'blocked')):
                    # 403 venant du proxy de l'environnement = domaine non autorisé
                    self.bloques.add(host)
                    raise Bloque(host)
                statut = e.code
                break
            except (urllib.error.URLError, OSError) as e:
                if essai < 2:
                    time.sleep(2)
                    continue
                self.bloques.add(host)
                raise Bloque(host) from e
        self._dernier[host] = time.time()
        if statut in (200, 404) and self.cache is not None:
            self.cache.ecrire(url, statut, body)
        return statut, body


# ------------------------------------------------------------------ ISBN
def chiffres(s):
    return re.sub(r'[^0-9Xx]', '', s or '').upper()


def isbn13_valide(s):
    if len(s) != 13 or not s.isdigit():
        return False
    return (10 - sum((1 if i % 2 == 0 else 3) * int(c) for i, c in enumerate(s[:12])) % 10) % 10 == int(s[12])


def isbn10_vers_13(s):
    b = '978' + s[:9]
    return b + str((10 - sum((1 if i % 2 == 0 else 3) * int(c) for i, c in enumerate(b)) % 10) % 10)


def isbn10(s):
    if not s.startswith('978'):
        return None
    b = s[3:12]
    c = (11 - sum((10 - i) * int(x) for i, x in enumerate(b)) % 11) % 11
    return b + ('X' if c == 10 else str(c))


def lire_isbn(path):
    """Lit un fichier texte (un ISBN par ligne, tolère tirets, espaces, ISBN-10, doublons)."""
    bons, rejets, vus = [], [], set()
    with open(path, encoding='utf-8-sig', errors='replace') as fh:
        for n, ligne in enumerate(fh, 1):
            brut = ligne.strip()
            if not brut or brut.startswith('#'):
                continue
            d = chiffres(brut.split(';')[0].split(',')[0].split('\t')[0])
            if len(d) == 10 and re.match(r'^\d{9}[\dX]$', d):
                d = isbn10_vers_13(d)
            if not isbn13_valide(d):
                rejets.append((n, brut))
                continue
            if d in vus:
                continue
            vus.add(d)
            bons.append(d)
    return bons, rejets


# ------------------------------------------------------------------ UNIMARC -> dict compact
# Format interne : {'ark': ..., 'ldr': ..., 'f': [[tag, ind1+ind2, [[code, valeur], ...]], ...]}
def _marcxml_vers_rec(node, ident):
    ldr = ''
    f = []
    for el in node:
        tag = etree.QName(el).localname
        if tag == 'leader':
            ldr = el.text or ''
        elif tag == 'datafield':
            ind = ((el.get('ind1') or ' ') + (el.get('ind2') or ' ')).replace('#', ' ')
            subs = [[sf.get('code'), sf.text or ''] for sf in el if etree.QName(sf).localname == 'subfield']
            f.append([el.get('tag'), ind, subs])
    return {'ark': ident, 'ldr': ldr, 'f': f}


def bnf_url(isbn):
    q = 'bib.isbn all "%s"' % isbn
    return ('https://catalogue.bnf.fr/api/SRU?version=1.2&operation=searchRetrieve&query='
            + urllib.parse.quote(q) + '&recordSchema=unimarcxchange&maximumRecords=10')


def bnf_parse(xml):
    root = etree.fromstring(xml.encode('utf-8'))
    recs = []
    for r in root.iter('{info:lc/xmlns/marcxchange-v2}record'):
        recs.append(_marcxml_vers_rec(r, r.get('id') or ''))
    return recs


def bnf(client, isbn):
    """Cherche en ISBN-13 puis en ISBN-10 (beaucoup de livres anciens ne sont indexés qu'en ISBN-10)."""
    st, body = client.get(bnf_url(isbn))
    recs = bnf_parse(body) if st == 200 else []
    via = ''
    if not recs and isbn10(isbn):
        st, body = client.get(bnf_url(isbn10(isbn)))
        recs = bnf_parse(body) if st == 200 else []
        via = isbn10(isbn) if recs else ''
    return {'recs': recs, 'via': via}


def sudoc(client, isbn):
    st, body = client.get('https://www.sudoc.fr/services/isbn2ppn/%s' % isbn)
    if st != 200:
        return {'recs': []}
    ppns = re.findall(r'<ppn>(\w+)</ppn>', body)
    recs = []
    for ppn in ppns[:3]:
        st, x = client.get('https://www.sudoc.fr/%s.xml' % ppn)
        if st == 200 and x.strip().startswith('<'):
            root = etree.fromstring(x.encode('utf-8'))
            recs.append(_marcxml_vers_rec(root, 'sudoc:' + ppn))
    return {'recs': recs}


def openlibrary(client, isbn):
    """Open Library (Internet Archive) : notice JSON, données ouvertes."""
    st, body = client.get('https://openlibrary.org/api/books?bibkeys=ISBN:%s&format=json&jscmd=data' % isbn)
    return {'texte': body if st == 200 else ''}


def googlebooks(client, isbn, cle=''):
    """Google Books : fonctionne sans clé avec un quota partagé ; une clé personnelle est possible."""
    url = 'https://www.googleapis.com/books/v1/volumes?q=isbn:%s' % isbn
    if cle:
        url += '&key=' + urllib.parse.quote(cle)
    st, body = client.get(url)
    return {'texte': body if st == 200 else ''}


def _txt(s):
    s = re.sub(r'<[^>]+>', ' ', s or '')
    return re.sub(r'\s+', ' ', html.unescape(s)).strip()


# ------------------------------------------------------------------ Motbis
def _cle(s):
    d = unicodedata.normalize('NFKD', (s or '').lower())
    d = ''.join(c for c in d if not unicodedata.combining(c))
    d = d.replace('œ', 'oe').replace('’', "'")
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9()\' -]', ' ', d)).strip()


def motbis_chercher(client, terme):
    """Autocomplétion Motbis : liste de {terme, urid, type ('D' descripteur, 'EP' employé pour), vers}."""
    url = 'https://www.reseau-canope.fr/motbis/autocomplete/termes/api?q=' + urllib.parse.quote(terme)
    st, body = client.get(url)
    if st != 200:
        return []
    try:
        data = json.loads(body)
    except ValueError:
        return []
    out = []
    for x in data:
        lab = x.get('label', '')
        typ = (re.search(r"<small class='([^']+)'", lab) or [None, ''])[1]
        vers = re.search(r"class='em'>.*?<span>D</span>(.*?)</span>", lab, re.S)
        if x.get('urid') and x['urid'] != '0':
            out.append({'terme': x['value'], 'urid': x['urid'], 'type': typ,
                        'vers': html.unescape(vers.group(1)).strip() if vers else ''})
    return out


def motbis_vedette(client, urid):
    """Nom du descripteur retenu pour un identifiant (secours si l'autocomplétion ne le donne pas)."""
    st, body = client.get('https://www.reseau-canope.fr/motbis/api/esd/' + urid)
    if st != 200:
        return ''
    m = re.search(r'class="[^"]*headerBoiteMilieuCenter[^"]*"[^>]*>(.*?)</', body, re.S)
    return _txt(m.group(1)) if m else ''


def motbis_valider(client, terme):
    """Vérifie qu'un terme est un descripteur Motbis.

    Renvoie (descripteur_officiel, urid, remarque) si le terme est un descripteur ou un
    non-descripteur renvoyant à un descripteur, sinon (None, None, [suggestions]).
    """
    k = _cle(terme)
    res = motbis_chercher(client, terme)
    mots = [m for m in re.split(r"[\s,'()-]+", terme) if len(m) > 3 and not m.isdigit()]
    mots = list(dict.fromkeys(mots[:1] + sorted(mots, key=len, reverse=True)[:1]))

    def exacts(lst):
        e = [r for r in lst if _cle(r['terme']) == k]
        if not e:  # « chat » -> « chat (mammifère) » : qualificatif accepté s'il est unique
            e = [r for r in lst if re.sub(r'\s*\(.*\)$', '', _cle(r['terme'])) == k]
            if len({r['urid'] for r in e}) != 1:
                e = []
        return e

    ex = exacts(res)
    for m in mots:  # l'autocomplétion échoue parfois sur les termes longs : on relance sur un mot
        if ex or m.lower() == terme.lower():
            break
        res += motbis_chercher(client, m)
        ex = exacts(res)
    if not ex:
        sugg = []
        for r in res:
            t = r['terme'] if r['type'] == 'D' else r['vers']
            if t and t not in sugg:
                sugg.append(t)
        return None, None, sugg[:8]
    r = next((x for x in ex if x['type'] == 'D'), ex[0])
    if r['type'] == 'D':
        return r['terme'], r['urid'], ''
    pref = r['vers'] or next((x['terme'] for x in res if x['urid'] == r['urid'] and x['type'] == 'D'), '') \
        or motbis_vedette(client, r['urid'])
    if pref:
        return pref, r['urid'], '« %s » est un non-descripteur : employer « %s »' % (r['terme'], pref)
    return None, None, []
