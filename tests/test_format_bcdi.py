"""Le fichier écrit doit suivre la structure des exports BCDI réels
(docs/format_memonotices.md), et non la seule DTD officielle mmnbcdi2009."""
import os

from lxml import etree

from notilib.moteur.assemblage import auteur, notice_vide
from notilib.moteur.export import DTD_VALIDATION, arbre_xml, ecrire_xml, octets_bcdi, valider

ICI = os.path.dirname(os.path.abspath(__file__))
IMPORT = os.path.join(ICI, 'donnees', 'import_bcdi')


def notice(**k):
    n = notice_vide('9782302045293')
    n.update({'title': 'Le Livre', 'cote': 'BD PAR', 'cat': 'BD'})
    n.update(k)
    return n


def generale(n):
    return arbre_xml([n]).find('NOTICES/NOTICE_GENERALE')


def test_un_bloc_auteurs_par_auteur_dans_l_ordre():
    auts = [auteur('Mathieu, Lunettes', 'Scénariste'), auteur('Bento', 'Illustrateur'),
            auteur('Dargaud', 'Auteur', collectivite=True)]
    g = generale(notice(auts=auts))
    balises = [e.tag for e in g]
    i = balises.index('AUTEURS_N')
    # les blocs suivent AUTEURS_N, un par auteur, puis FONCTIONS_N
    assert balises[i:i + 5] == ['AUTEURS_N', 'AUTEURS', 'AUTEURS', 'AUTEURS', 'FONCTIONS_N']
    assert g.findtext('AUTEURS_N') == 'Mathieu, Lunettes / Bento / Dargaud /'
    assert [b.findtext('AUTEUR_A') for b in g.findall('AUTEURS')] == ['Mathieu, Lunettes', 'Bento', 'Dargaud']
    assert [b.findtext('TYPE_AUTEUR_A') for b in g.findall('AUTEURS')] == \
        ['Personne physique', 'Personne physique', 'Collectivité']
    assert g.findtext('FONCTIONS_N') == 'Scénariste / Illustrateur / Auteur /'
    assert all(len(b.findall('AUTEUR_A')) == 1 for b in g.findall('AUTEURS'))


def test_dates_de_chaque_auteur():
    a1 = dict(auteur('Hugo, Victor'), dates='1802-1885')
    a2 = dict(auteur('Rossignol, Jean'), dates='1950-')
    blocs = generale(notice(auts=[a1, a2])).findall('AUTEURS')
    assert [b.findtext('DATE_DE_NAISSANCE_A') for b in blocs] == ['1802', '1950']
    assert [b.findtext('DATE_DE_DECES_A') for b in blocs] == ['1885', None]


def test_un_bloc_editeurs_par_editeur():
    g = generale(notice(pubs=['Casterman', 'Rue de Sèvres']))
    assert g.findtext('EDITEURS_N') == 'Casterman / Rue de Sèvres /'
    assert [b.findtext('EDITEUR_E') for b in g.findall('EDITEURS')] == ['Casterman', 'Rue de Sèvres']


def test_formats_des_valeurs():
    g = generale(notice(langs=['Fre', 'eng'], divers='Prix Sorcières 2023', date_per='2030',
                        support='Multi-support', typedoc='Document multi-support'))
    assert g.findtext('ISBN_N') == '9782302045293 /'
    assert g.findtext('CODE_BARRE_N') == '9782302045293'
    assert g.findtext('LANGUE_N') == 'fre/eng/'
    assert g.findtext('DIVERS_N') == 'Prix Sorcières 2023 /'
    assert g.findtext('DATE_PEREMPTION_N') == '2030'
    assert g.find('DIVNOT_N') is None and g.find('DATE_PER_N') is None
    assert g.findtext('SUPPORT_N') == 'Multisupport'
    assert g.findtext('TYPE_DOC_N') == 'Document multisupport'


def test_fichier_comme_bcdi(tmp_path):
    chemin = str(tmp_path / 'n.xml')
    n = notice(auts=[auteur('Bento')], resume='Prix : 12 € — « Œuvre »')
    assert ecrire_xml([n], chemin) == []
    octets = open(chemin, 'rb').read()
    assert octets.startswith(b'<?xml version="1.0" encoding="windows-1252" ?>\r\n<MEMO_NOTICES>\r\n<NOTICES>\r\n')
    assert b'\n ' not in octets and b'\r\n' in octets and octets.count(b'\n') == octets.count(b'\r\n')
    assert '€'.encode('windows-1252') in octets
    assert etree.fromstring(octets).findtext('.//RESUME_N').startswith('Prix : 12 €')


def test_dtd_reelle_et_fichiers_d_essai_d_import():
    dtd = etree.DTD(open(DTD_VALIDATION, 'rb'))
    ok = etree.parse(os.path.join(IMPORT, 'un_bloc_par_auteur.xml'))
    deux = etree.parse(os.path.join(IMPORT, 'deux_auteurs_dans_un_bloc.xml'))
    assert dtd.validate(ok)
    # BCDI n'écrit jamais deux AUTEUR_A dans le même bloc
    assert not dtd.validate(deux)


def test_notice_vide_valide():
    assert valider(arbre_xml([notice()])) == []
    assert octets_bcdi(arbre_xml([notice()])).endswith(b'</MEMO_NOTICES>\r\n')
