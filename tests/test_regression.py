"""Le moteur doit redonner, notice par notice, le fichier livré pour les 1 234 livres
du CDI Juliette Adam. Les 11 livres absents de la BnF et du Sudoc avaient été catalogués
d'après Mollat, source retirée du logiciel : ils sont absents de la référence et le moteur
doit les signaler comme introuvables."""
import glob
import json
import os

from lxml import etree

from notilib.moteur.assemblage import assembler_lot
from notilib.moteur.export import arbre_xml, valider
from notilib.moteur.reglages import Reglages

ICI = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(ICI, 'donnees')


def charger_reponses():
    reponses = {}
    for source, motif in (('BnF', 'bnf_*.json'), ('Sudoc', 'sudoc_*.json')):
        for p in sorted(glob.glob(os.path.join(D, motif))):
            with open(p, encoding='utf-8') as fh:
                for isbn, r in json.load(fh):
                    reponses.setdefault(isbn, {})[source] = r
    return reponses


def isbns_du_lot():
    with open(os.path.join(D, 'isbn_1234.txt'), encoding='utf-8') as fh:
        return [l.strip() for l in fh if l.strip()]


def par_isbn(racine):
    out = {}
    for g in racine.iter('NOTICE_GENERALE'):
        d = g.find('DATE_SAISIE_N')
        if d is not None:
            d.text = 'X'
        for el in g.iter():
            el.tail = None
            if el.text is not None and not el.text.strip():
                el.text = None
        out[g.findtext('ISBN_N')] = etree.tostring(g, encoding='unicode')
    return out


def test_meme_xml_que_le_lot_livre():
    isbns = isbns_du_lot()
    # sans enrichissement, la notice Notilib doit reproduire exactement le premier catalogage
    notices, absents = assembler_lot(isbns, charger_reponses(), Reglages(enrichir=False))
    racine = arbre_xml(notices)
    assert valider(racine) == []
    ref = par_isbn(etree.parse(os.path.join(D, 'reference_1223.xml')).getroot())
    assert len(ref) == 1223 and len(absents) == 11 and not set(absents) & set(ref)
    nouv = par_isbn(racine)
    differences = [i for i in ref if ref[i] != nouv.get(i)]
    assert differences == [], '%d notices diffèrent, par ex. %s' % (len(differences), differences[:5])
