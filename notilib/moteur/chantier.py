"""Un chantier = un lot d'ISBN en cours de catalogage, enregistré dans un seul fichier SQLite.

On peut fermer le logiciel et reprendre le lendemain : le fichier garde la liste des
ISBN, les réponses des catalogues, les choix et les corrections de la documentaliste,
ainsi qu'un cache des réponses HTTP (pour ne pas réinterroger la BnF).
Sauvegarder un chantier, c'est copier ce fichier.
"""
from __future__ import annotations

import datetime
import json
import re
import sqlite3
import threading

from .reglages import Reglages
from .sources import chiffres, isbn13_valide, isbn10_vers_13

EXTENSION = '.chantier'

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (cle TEXT PRIMARY KEY, valeur TEXT);
CREATE TABLE IF NOT EXISTS livre (
    isbn TEXT PRIMARY KEY,
    rang INTEGER NOT NULL,
    saisie TEXT,
    recherche TEXT NOT NULL DEFAULT 'a_faire',      -- a_faire, faite
    validation TEXT NOT NULL DEFAULT 'a_valider',   -- a_valider, validee, a_revoir
    principale TEXT,                                -- source choisie à la main (NULL = ordre des réglages)
    corrections TEXT NOT NULL DEFAULT '{}'          -- {version: {champ: valeur}} saisis à la main
);
CREATE TABLE IF NOT EXISTS reponse (
    isbn TEXT NOT NULL, source TEXT NOT NULL, contenu TEXT NOT NULL, date TEXT NOT NULL,
    PRIMARY KEY (isbn, source)
);
CREATE TABLE IF NOT EXISTS cache_http (url TEXT PRIMARY KEY, statut INTEGER, texte TEXT, date TEXT);
"""

ETATS_VALIDATION = ('a_valider', 'validee', 'a_revoir')


def _maintenant():
    return datetime.datetime.now().isoformat(timespec='seconds')


def analyser_saisie(texte):
    """Découpe un texte collé, scanné ou lu dans un fichier en ISBN-13 valides.

    Tolère tirets, espaces, ISBN-10, lignes vides, colonnes séparées par ; , ou tabulation.
    Renvoie (isbn_valides_dans_l_ordre, rejets[(n° de ligne, texte)], doublons[isbn]).
    """
    bons, rejets, doublons, vus = [], [], [], set()
    for n, ligne in enumerate(texte.splitlines(), 1):
        brut = ligne.strip()
        if not brut or brut.startswith('#'):
            continue
        d = chiffres(re.split(r'[;,\t]', brut)[0])
        if len(d) == 10 and re.match(r'^\d{9}[\dX]$', d):
            d = isbn10_vers_13(d)
        if not isbn13_valide(d):
            rejets.append((n, brut))
            continue
        if d in vus:
            doublons.append(d)
            continue
        vus.add(d)
        bons.append(d)
    return bons, rejets, doublons


class Chantier:
    def __init__(self, chemin):
        self.chemin = chemin
        self._local = threading.local()
        with self._cx() as cx:
            cx.executescript(SCHEMA)
            if self.meta('cree_le') is None:
                self._set_meta(cx, 'cree_le', _maintenant())
                self._set_meta(cx, 'version_schema', '1')

    # Une connexion par fil d'exécution : la recherche tourne en arrière-plan.
    def _cx(self):
        cx = getattr(self._local, 'cx', None)
        if cx is None:
            cx = sqlite3.connect(self.chemin, timeout=30)
            cx.execute('PRAGMA journal_mode=WAL')
            self._local.cx = cx
        return cx

    def fermer(self):
        cx = getattr(self._local, 'cx', None)
        if cx is not None:
            cx.close()
            self._local.cx = None

    # ------------------------------------------------------------------ méta
    def meta(self, cle, defaut=None):
        r = self._cx().execute('SELECT valeur FROM meta WHERE cle=?', (cle,)).fetchone()
        return r[0] if r else defaut

    @staticmethod
    def _set_meta(cx, cle, valeur):
        cx.execute('INSERT OR REPLACE INTO meta VALUES (?, ?)', (cle, valeur))

    def definir_meta(self, cle, valeur):
        with self._cx() as cx:
            self._set_meta(cx, cle, valeur)

    @property
    def nom(self):
        return self.meta('nom', '')

    def reglages(self, defaut=None):
        """Réglages figés dans le chantier (sinon ceux du poste, passés en `defaut`)."""
        v = self.meta('reglages')
        return Reglages.depuis_dict(json.loads(v)) if v else (defaut or Reglages())

    def figer_reglages(self, reglages):
        self.definir_meta('reglages', json.dumps(reglages.vers_dict(), ensure_ascii=False))

    # ------------------------------------------------------------------ ISBN
    def ajouter(self, texte):
        """Ajoute les ISBN d'un texte. Renvoie (ajoutés, rejets, doublons) ;
        un ISBN déjà présent dans le chantier compte comme doublon."""
        bons, rejets, doublons = analyser_saisie(texte)
        with self._cx() as cx:
            rang = cx.execute('SELECT COALESCE(MAX(rang), 0) FROM livre').fetchone()[0]
            ajoutes = []
            for isbn in bons:
                if cx.execute('SELECT 1 FROM livre WHERE isbn=?', (isbn,)).fetchone():
                    doublons.append(isbn)
                    continue
                rang += 1
                cx.execute('INSERT INTO livre (isbn, rang, saisie) VALUES (?, ?, ?)', (isbn, rang, isbn))
                ajoutes.append(isbn)
        return ajoutes, rejets, doublons

    def retirer(self, isbn):
        with self._cx() as cx:
            cx.execute('DELETE FROM livre WHERE isbn=?', (isbn,))
            cx.execute('DELETE FROM reponse WHERE isbn=?', (isbn,))

    def isbns(self, recherche=None, validation=None):
        q, p = 'SELECT isbn FROM livre WHERE 1=1', []
        if recherche:
            q += ' AND recherche=?'; p.append(recherche)
        if validation:
            q += ' AND validation=?'; p.append(validation)
        return [r[0] for r in self._cx().execute(q + ' ORDER BY rang', p)]

    def compter(self):
        cx = self._cx()
        total = cx.execute('SELECT COUNT(*) FROM livre').fetchone()[0]
        faites = cx.execute("SELECT COUNT(*) FROM livre WHERE recherche='faite'").fetchone()[0]
        par_etat = dict(cx.execute('SELECT validation, COUNT(*) FROM livre GROUP BY validation').fetchall())
        return {'total': total, 'recherches_faites': faites,
                **{e: par_etat.get(e, 0) for e in ETATS_VALIDATION}}

    # ------------------------------------------------------------------ réponses des catalogues
    def enregistrer_reponse(self, isbn, source, contenu):
        with self._cx() as cx:
            cx.execute('INSERT OR REPLACE INTO reponse VALUES (?, ?, ?, ?)',
                       (isbn, source, json.dumps(contenu, ensure_ascii=False), _maintenant()))

    def marquer_recherche_faite(self, isbn):
        with self._cx() as cx:
            cx.execute("UPDATE livre SET recherche='faite' WHERE isbn=?", (isbn,))

    def reponses(self, isbn=None):
        """{isbn: {source: {'recs': [...], 'via': ...}}} pour tout le chantier ou un ISBN."""
        q, p = 'SELECT isbn, source, contenu FROM reponse', ()
        if isbn:
            q += ' WHERE isbn=?'; p = (isbn,)
        out = {}
        for i, s, c in self._cx().execute(q, p):
            out.setdefault(i, {})[s] = json.loads(c)
        return out

    def date_reponse(self, isbn, source):
        r = self._cx().execute('SELECT date FROM reponse WHERE isbn=? AND source=?', (isbn, source)).fetchone()
        return r[0] if r else None

    # ------------------------------------------------------------------ choix et corrections
    @staticmethod
    def _par_version(texte):
        """Corrections rangées par version ; l'ancien format à plat (avant Notilib) est
        rattaché à la version Notilib."""
        c = json.loads(texte or '{}')
        if c and not all(isinstance(v, dict) for v in c.values()):
            c = {'Notilib': c}
        return c

    def choix(self):
        """{isbn: {'principale': ..., 'corrections': {version: {...}}}} pour `assemblage.assembler_lot`."""
        out = {}
        for isbn, princ, corr in self._cx().execute('SELECT isbn, principale, corrections FROM livre'):
            c = self._par_version(corr)
            if princ or c:
                out[isbn] = {'principale': princ, 'corrections': c}
        return out

    def choisir_principale(self, isbn, source):
        with self._cx() as cx:
            cx.execute('UPDATE livre SET principale=? WHERE isbn=?', (source, isbn))

    def principale(self, isbn):
        r = self._cx().execute('SELECT principale FROM livre WHERE isbn=?', (isbn,)).fetchone()
        return r[0] if r else None

    def corriger(self, isbn, champ, valeur, version='Notilib'):
        """Enregistre une valeur saisie à la main dans une version (None efface la correction)."""
        with self._cx() as cx:
            r = cx.execute('SELECT corrections FROM livre WHERE isbn=?', (isbn,)).fetchone()
            c = self._par_version(r[0]) if r else {}
            v = c.setdefault(version, {})
            if valeur is None:
                v.pop(champ, None)
            else:
                v[champ] = valeur
            if not v:
                c.pop(version)
            cx.execute('UPDATE livre SET corrections=? WHERE isbn=?', (json.dumps(c, ensure_ascii=False), isbn))

    def effacer_corrections(self, isbn, version):
        with self._cx() as cx:
            r = cx.execute('SELECT corrections FROM livre WHERE isbn=?', (isbn,)).fetchone()
            c = self._par_version(r[0]) if r else {}
            c.pop(version, None)
            cx.execute('UPDATE livre SET corrections=? WHERE isbn=?', (json.dumps(c, ensure_ascii=False), isbn))

    def corrections(self, isbn, version=None):
        """Toutes les corrections {version: {...}}, ou celles d'une version."""
        r = self._cx().execute('SELECT corrections FROM livre WHERE isbn=?', (isbn,)).fetchone()
        c = self._par_version(r[0]) if r else {}
        return c if version is None else c.get(version, {})

    def valider(self, isbn, etat='validee'):
        assert etat in ETATS_VALIDATION
        with self._cx() as cx:
            cx.execute('UPDATE livre SET validation=? WHERE isbn=?', (etat, isbn))

    def valider_plusieurs(self, isbns, etat='validee'):
        """Change l'état de validation de plusieurs livres d'un coup."""
        assert etat in ETATS_VALIDATION
        with self._cx() as cx:
            cx.executemany('UPDATE livre SET validation=? WHERE isbn=?', [(etat, i) for i in isbns])

    def etat(self, isbn):
        r = self._cx().execute('SELECT validation FROM livre WHERE isbn=?', (isbn,)).fetchone()
        return r[0] if r else None

    # ------------------------------------------------------------------ cache HTTP (pour sources.Client)
    def lire(self, url):
        r = self._cx().execute('SELECT statut, texte FROM cache_http WHERE url=?', (url,)).fetchone()
        return (r[0], r[1]) if r else None

    def ecrire(self, url, statut, texte):
        with self._cx() as cx:
            cx.execute('INSERT OR REPLACE INTO cache_http VALUES (?, ?, ?, ?)', (url, statut, texte, _maintenant()))
