import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import json, os

from notices_bcdi.moteur.assemblage import assembler_lot, notices_par_version, indices_series, choisir_enregistrement
from notices_bcdi.moteur.chantier import Chantier, analyser_saisie
from notices_bcdi.moteur.export import arbre_xml, valider
from notices_bcdi.moteur.recherche import chercher
from notices_bcdi.moteur.reglages import Reglages
from notices_bcdi.moteur.regles import calculer_cote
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
    from notices_bcdi.moteur import recherche
    monkeypatch.setitem(recherche.SOURCES, 'BnF', lambda c, i: REP[i].get('BnF', {'recs': []}))
    monkeypatch.setitem(recherche.SOURCES, 'Sudoc', lambda c, i: REP[i].get('Sudoc', {'recs': []}))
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
    ch_choix = {'9782012009158': {'corrections': {'cote': 'R PAV-S', 'cat': 'T'}}}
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
    rg = Reglages(); rg.prefixes['P'] = 'POE'; rg.mot_tome = 'Tome'
    p = str(tmp_path / 'r.json'); rg.enregistrer(p)
    r2 = Reglages.charger(p)
    assert r2.prefixes['P'] == 'POE' and r2.prefixes['R'] == 'R' and r2.mot_tome == 'Tome'


def test_versions_comparables():
    isbn = '9782070538515'
    versions = {s: choisir_enregistrement(isbn, r) for s, r in REP[isbn].items()}
    hints, sc = indices_series([isbn], {isbn: versions})
    par_v = notices_par_version(isbn, versions, hints, sc)
    assert 'BnF' in par_v and all(v['cote'] for v in par_v.values())


def test_notice_saisie_a_la_main():
    from notices_bcdi.moteur.assemblage import auteur
    choix = {'9782723494274': {'corrections': {'title': 'D. Gray-Man. Vol. 07', 'cat': 'M', 'series': 'D. Gray-Man',
                                               'auts': [auteur('Hoshino, Katsura')]}}}
    notices, absents = assembler_lot(['9782723494274'], {}, choix=choix)
    assert absents == [] and notices[0]['cote'] == 'M DGR' and notices[0]['src'] == 'Saisie manuelle'
    assert valider(arbre_xml(notices)) == []
