import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import json, os

from notilib.moteur.assemblage import assembler_lot, versions_du_livre, indices_series, choisir_enregistrement, enregistrements
from notilib.moteur.chantier import Chantier, analyser_saisie
from notilib.moteur.export import arbre_xml, valider
from notilib.moteur.recherche import chercher
from notilib.moteur.reglages import Reglages
from notilib.moteur.regles import calculer_cote
from test_regression import charger_reponses

REP = charger_reponses()


def test_analyser_saisie():
    bons, rejets, doublons = analyser_saisie('978-2-07-053851-5\n2070538516\n\nabc\n9782070538515 ; x\n9782070538514')
    assert bons == ['9782070538515']
    assert [b for _, b in rejets] == ['abc', '9782070538514']
    assert doublons == ['9782070538515', '9782070538515']


class FauxClient:
    """Rejoue les réponses du premier lot sans réseau."""


def test_chantier_complet(tmp_path, monkeypatch):
    from notilib.moteur import recherche
    monkeypatch.setitem(recherche.SOURCES, 'BnF', lambda c, i: REP[i].get('BnF', {'recs': []}))
    monkeypatch.setitem(recherche.SOURCES, 'Sudoc', lambda c, i: REP[i].get('Sudoc', {'recs': []}))
    monkeypatch.setitem(recherche.SOURCES, 'Open Library', lambda c, i: {'texte': ''})
    monkeypatch.setitem(recherche.SOURCES, 'Google Books', lambda c, i, k='': {'texte': ''})
    ch = Chantier(str(tmp_path / 'essai.chantier'))
    ajoutes, rejets, doublons = ch.ajouter('9782012009158\n9782070538515\n9782723494274\nxx\n9782012009158')
    assert len(ajoutes) == 3 and len(rejets) == 1 and doublons == ['9782012009158']
    fait, err = chercher(ch, client=object())
    assert (fait, err) == (3, '') and ch.isbns(recherche='a_faire') == []
    # correction manuelle de la catégorie : la cote suit
    ch.corriger('9782012009158', 'cat', 'VO')
    ch.valider('9782012009158')
    ch.fermer()
    ch = Chantier(str(tmp_path / 'essai.chantier'))   # reprise le lendemain
    notices, absents = assembler_lot(ch.isbns(), ch.reponses(), ch.reglages(), ch.choix())
    assert absents == ['9782723494274']
    n = {x['isbn']: x for x in notices}
    assert n['9782012009158']['cote'] == 'VO PAV' and n['9782012009158']['corrige'] == ['cat']
    assert valider(arbre_xml(notices)) == []
    assert ch.compter()['validee'] == 1


def test_cote_saisie_a_la_main_jamais_ecrasee():
    ch_choix = {'9782012009158': {'corrections': {'Notilib': {'cote': 'R PAV-S', 'cat': 'T'}}}}
    notices, _ = assembler_lot(['9782012009158'], {'9782012009158': REP['9782012009158']}, choix=ch_choix)
    assert notices[0]['cote'] == 'R PAV-S'


def test_reglages_autre_cdi():
    rg = Reglages(decimales_dewey=3, nb_lettres=4)
    rg.prefixes['R'] = 'RP'
    assert calculer_cote('R', auteur='Pullman', reglages=rg)[0] == 'RP PULL'
    assert calculer_cote('DOC', dewey='944.036', auteur='Coppin', reglages=rg)[0] == '944.036 COPP'
    assert calculer_cote('DOC', auteur='Coppin', reglages=rg)[0] == '? COPP'
    assert calculer_cote('BD', titre='Les Seuls', serie='Seuls', reglages=rg)[0] == 'BD SEUL'


def test_reglages_fichier(tmp_path):
    rg = Reglages(); rg.prefixes['P'] = 'POE'; rg.mots_tome['BD'] = 'Tome'
    p = str(tmp_path / 'r.json'); rg.enregistrer(p)
    r2 = Reglages.charger(p)
    assert r2.prefixes['P'] == 'POE' and r2.prefixes['R'] == 'R' and r2.mot_tome('BD') == 'Tome' and r2.mot_tome('M') == 'Vol.'


def test_versions_comparables():
    isbn = '9782070538515'
    recs = {isbn: enregistrements(isbn, REP[isbn])}
    hints, sc = indices_series([isbn], recs)
    vs = versions_du_livre(isbn, REP[isbn], hints, sc)
    assert list(vs)[0] == 'Notilib' and 'BnF' in vs
    assert vs['Notilib']['cote'] and vs['BnF']['cote'] == ''      # BnF brute : pas de cote
    assert vs['Notilib']['src'] == 'Notilib' and vs['BnF']['src'] == 'BnF'


def test_corrections_par_version(tmp_path):
    ch = Chantier(str(tmp_path / 'v.chantier'))
    ch.ajouter('9782070538515')
    ch.corriger('9782070538515', 'title', 'Titre corrigé', version='BnF')
    ch.corriger('9782070538515', 'cote', 'R XYZ')
    assert ch.corrections('9782070538515') == {'BnF': {'title': 'Titre corrigé'}, 'Notilib': {'cote': 'R XYZ'}}
    ch.choisir_principale('9782070538515', 'BnF')
    notices, _ = assembler_lot(['9782070538515'], {'9782070538515': REP['9782070538515']}, choix=ch.choix())
    assert notices[0]['title'] == 'Titre corrigé' and notices[0]['src'] == 'BnF' and notices[0]['corrige'] == ['title']


def test_open_library_et_google_books():
    from notilib.moteur import versions as V
    ol = {'texte': json.dumps({'ISBN:9780000000002': {'title': 'Le Livre', 'subtitle': 'roman',
          'authors': [{'name': 'Marie Dupont'}], 'publishers': [{'name': 'Gallimard'}],
          'publish_date': 'March 2004', 'number_of_pages': 212}})}
    gb = {'texte': json.dumps({'items': [{'volumeInfo': {'title': 'Le Livre', 'authors': ['Marie Dupont'],
          'description': '<p>Un résumé.</p>', 'language': 'fr', 'publishedDate': '2004-03-01',
          'industryIdentifiers': [{'identifier': '9780000000002'}]}}]})}
    vs = versions_du_livre('9780000000002', {'Open Library': ol, 'Google Books': gb}, {}, {})
    assert list(vs) == ['Notilib', 'Open Library', 'Google Books']
    n = vs['Notilib']
    assert n['title'] == 'Le Livre : roman' and n['auts'][0]['name'] == 'Dupont, Marie'
    assert n['cote'] == 'R DUP' and n['resume'] == 'Un résumé.' and n['langs'] == ['Fre']
    assert valider(arbre_xml([n])) == []


def test_ancien_format_de_corrections(tmp_path):
    ch = Chantier(str(tmp_path / 'a.chantier'))
    ch.ajouter('9782070538515')
    with ch._cx() as cx:
        cx.execute("UPDATE livre SET corrections=?", (json.dumps({'cote': 'R AAA'}),))
    assert ch.corrections('9782070538515') == {'Notilib': {'cote': 'R AAA'}}


def test_notice_saisie_a_la_main():
    from notilib.moteur.assemblage import auteur
    choix = {'9782723494274': {'corrections': {'Notilib': {
        'title': 'D. Gray-Man. Vol. 07', 'cat': 'M', 'series': 'D. Gray-Man', 'auts': [auteur('Hoshino, Katsura')]}}}}
    notices, absents = assembler_lot(['9782723494274'], {}, choix=choix)
    assert absents == [] and notices[0]['cote'] == 'M DGR' and notices[0]['src'] == 'Saisie manuelle'
    assert valider(arbre_xml(notices)) == []


# ------------------------------------------------------------------ V0.2
def _rec_tome(serie, num, titre):
    return {'ark': 'x', 'f': [['200', '1 ', [['a', titre]]], ['461', ' 0', [['t', serie], ['v', num]]]]}


def test_titre_numero_sans_mot_et_virgule():
    from notilib.moteur.regles import build_title
    rec = _rec_tome('Paris-Saint-Germain Academy', '1', 'Une équipe de rêve')
    rg = Reglages(chiffres_tome=1, separateur_tome=', ')
    rg.mots_tome['R'] = ''
    assert build_title(rec, 'R', reglages=rg)[0] == 'Paris-Saint-Germain Academy. 1, Une équipe de rêve'
    assert build_title(rec, 'R')[0] == 'Paris-Saint-Germain Academy. T. 01. Une équipe de rêve'


def test_numero_de_tome_dans_la_cote():
    rg = Reglages()
    assert calculer_cote('BD', auteur='Drouin', titre='X', serie='Drôles', reglages=rg, tome='01')[0] == 'BD DRO'
    rg.tome_dans_cote['BD'] = True
    assert calculer_cote('BD', titre='X', serie='Drôles', reglages=rg, tome='01')[0] == 'BD DRO 1'
    assert calculer_cote('BD', titre='X', serie='Drôles', reglages=rg, tome='')[0] == 'BD DRO'
    assert calculer_cote('R', auteur='Pullman', reglages=rg, tome='02')[0] == 'R PUL'
    # dans un lot : le manga (série) reçoit son numéro, la notice est inchangée sinon
    rg.tome_dans_cote['M'] = True
    isbn = '9782070538515'
    n = assembler_lot([isbn], {isbn: REP[isbn]}, rg)[0][0]
    if n['collno']:
        assert n['cote'].endswith(' ' + n['collno'].lstrip('0')) == (rg.famille(n['cat']) in ('BD', 'M'))


def test_categories_personnalisees():
    rg = Reglages()
    assert [c for c, _ in rg.categories()][:5] == ['R', 'R-FAN', 'R-POL', 'R-SF', 'R-BIO']
    assert rg.categorie_precise('R', ['Romans policiers']) == 'R-POL'
    assert rg.categorie_precise('R', ['Science-fiction']) == 'R-SF'
    assert rg.categorie_precise('R', ['Récits personnels']) == 'R-BIO'
    assert rg.categorie_precise('BD', ['Romans policiers']) == 'BD'   # pas de variante BD
    assert rg.categorie_precise('R', ['Romans']) == 'R'
    assert rg.categorie_precise('R', ['Autobiographies']) == 'R-BIO'
    rg.categories_perso.append({'cle': 'R-1', 'libelle': 'Roman historique', 'famille': 'R',
                                'mots': ['roman historique']})
    assert rg.categorie_precise('R', ['Romans historiques']) == 'R-1'
    assert rg.categorie_precise('R', ['Histoire', 'Romans']) == 'R'
    # par défaut, préfixe et mot de tome hérités de la famille : cote inchangée
    assert rg.prefixe('R-FAN') == 'R' and rg.mot_tome('R-FAN') == 'T.'
    assert calculer_cote('R-POL', auteur='Leblanc', reglages=rg)[0] == 'R LEB'
    rg.prefixes['R-POL'] = 'RP'
    assert calculer_cote('R-POL', auteur='Leblanc', reglages=rg)[0] == 'RP LEB'
    # une catégorie supprimée retombe sur « Roman »
    assert rg.famille('R-XYZ') == 'R' and rg.libelle('R-XYZ') == 'R-XYZ'


def test_categories_perso_dans_un_lot():
    isbns = list(REP)[:400]
    rg = Reglages()
    rg.prefixes['R-FAN'] = 'RF'
    notices, _ = assembler_lot(isbns, {i: REP[i] for i in isbns}, rg)
    fan = [n for n in notices if n['cat'] == 'R-FAN']
    assert fan and all(n['cote'].startswith('RF ') and n['nature'] == 'Roman' and n['tn'] == 'Fiction' for n in fan)
    assert valider(arbre_xml(notices)) == []


def test_anciens_reglages_recoivent_les_categories_par_defaut(tmp_path):
    p = tmp_path / 'r.json'
    p.write_text(json.dumps({'prefixes': {'R': 'RO'}, 'mots_tome': {'BD': 'Tome'}}), encoding='utf-8')
    rg = Reglages.charger(str(p))
    assert rg.perso('R-FAN') and rg.prefixe('R-FAN') == 'RO' and rg.sep_tome() == '. '
    assert rg.mot_tome('BD') == 'Tome' and not rg.tome_en_cote('BD')
    rg.categories_perso = []
    rg.enregistrer(str(p))
    assert Reglages.charger(str(p)).categories_perso == []
