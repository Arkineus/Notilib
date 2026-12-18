"""Essai de l'interface sans écran (Qt « offscreen ») : saisie, recherche, validation, export."""
import os
import re
import sys

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, os.path.dirname(__file__))
pytest.importorskip('PySide6')

from PySide6.QtCore import QCoreApplication, Qt  # noqa: E402
from PySide6.QtWidgets import QMessageBox  # noqa: E402

from notilib.moteur import recherche  # noqa: E402
from test_regression import charger_reponses  # noqa: E402

REP = charger_reponses()
LOT = ['9782012009158', '9782070538515', '9782723494274', '9782070530397', '9782016288290']
CAPTURES = os.environ.get('CAPTURES')


@pytest.fixture
def fenetre(qtbot, tmp_path, monkeypatch):
    monkeypatch.setitem(recherche.SOURCES, 'BnF', lambda c, i: REP.get(i, {}).get('BnF', {'recs': []}))
    monkeypatch.setitem(recherche.SOURCES, 'Sudoc', lambda c, i: REP.get(i, {}).get('Sudoc', {'recs': []}))
    monkeypatch.setitem(recherche.SOURCES, 'Open Library', lambda c, i: {'texte': ''})
    monkeypatch.setitem(recherche.SOURCES, 'Google Books', lambda c, i, k='': {'texte': ''})
    from PySide6.QtCore import QStandardPaths
    QStandardPaths.setTestModeEnabled(True)
    QCoreApplication.setOrganizationName('Notilib-tests')
    from notilib.interface.fenetre import dossier_config
    if os.path.exists(os.path.join(dossier_config(), 'reglages.json')):   # pas de reste d'un essai précédent
        os.remove(os.path.join(dossier_config(), 'reglages.json'))
    QCoreApplication.setOrganizationName('Notilib-tests')
    from notilib.interface.fenetre import Fenetre
    from notilib.moteur.chantier import Chantier
    from PySide6.QtWidgets import QApplication
    from notilib.interface import theme
    theme.appliquer(QApplication.instance())
    f = Fenetre()
    qtbot.addWidget(f)
    f.resize(1180, 780)
    f.show()
    ch = Chantier(str(tmp_path / 'CDI essai.chantier'))
    ch.definir_meta('nom', 'CDI essai')
    f._ouvrir_chantier(ch)
    return f


def capture(f, nom):
    if CAPTURES:
        from PySide6.QtWidgets import QApplication
        QApplication.processEvents()
        os.makedirs(CAPTURES, exist_ok=True)
        f.grab().save(os.path.join(CAPTURES, nom + '.png'))


def test_parcours_complet(fenetre, qtbot, tmp_path, monkeypatch):
    f = fenetre
    s = f.saisie
    s.scan.setText('978-2-01-200915-8')
    s._scan()
    s.liste.setPlainText('\n'.join(LOT[1:]) + '\npas un isbn')
    s._ajouter_liste()
    assert f.modele.chantier.compter()['total'] == 5
    assert 'illisible' in s.retour.text()
    capture(f, '1_saisie')
    s._clic_chercher()
    qtbot.waitUntil(lambda: not f.recherche.en_cours, timeout=10000)
    assert not f.modele.chantier.isbns(recherche='a_faire')

    f.nav.setCurrentRow(1)
    v = f.validation
    assert v.liste.count() == 5
    # le manga D. Gray-Man n'est dans aucun catalogue : voyant rouge, saisie à la main
    v.cherche.setText('9782723494274')
    assert v.liste.count() == 1 and v.isbn == '9782723494274'
    v.editeurs['title'].setPlainText('D. Gray-Man. Vol. 07. Le destructeur du temps')
    v.editeurs['cat'].setCurrentIndex(v.editeurs['cat'].findData('M'))
    v._enregistrer('cat')
    v.editeurs['coll'].setText('D. Gray-Man')
    v.editeurs['auts'].setPlainText('Hoshino, Katsura')
    v.editeurs['fonctions'].setPlainText('Auteur')
    v._tout_enregistrer()
    v.editeurs['coll'].setText('D. Gray-Man')
    n = f.modele.notice('9782723494274')
    assert n['title'].startswith('D. Gray-Man') and n['cat'] == 'M' and n['cote'] == 'M DGR'
    assert n['auts'][0]['name'] == 'Hoshino, Katsura'
    v.cherche.clear()
    # première notice : correction de la catégorie, la cote suit
    v.liste.setCurrentRow(0)
    isbn = v.isbn
    v.editeurs['cat'].setCurrentIndex(v.editeurs['cat'].findData('T'))
    v._enregistrer('cat')
    assert f.modele.notice(isbn)['cote'].startswith('T ')
    assert v.libelles['cat'].property('modifie') and v.editeurs['cat'].property('modifie')
    assert not v.libelles['title'].property('modifie')
    v.onglets.setCurrentIndex(1)
    capture(f, '2b_analyse')
    v.onglets.setCurrentIndex(0)
    # la notice BnF reste telle que récupérée ; on peut la prendre comme notice de départ et la modifier
    v.source.setCurrentIndex(v.source.findData('BnF'))
    v._source_choisie(0)
    assert v.version == 'BnF' and f.modele.notice(isbn)['cote'] == ''
    v.editeurs['cote'].setText('T XYZ')
    v._tout_enregistrer(); v._afficher()
    assert v.editeurs['cote'].property('modifie') and f.modele.notice(isbn)['cote'] == 'T XYZ'
    assert f.modele.chantier.corrections(isbn) == {'Notilib': {'cat': 'T'}, 'BnF': {'cote': 'T XYZ'}}
    v.source.setCurrentIndex(v.source.findData('Notilib'))
    v._source_choisie(0)
    capture(f, '2_validation')
    # validation groupée : d'abord les livres sans remarque, puis une sélection
    verts = v.livres_pour('verts')
    v._valider_groupe('verts', confirmer=False)
    assert f.modele.chantier.compter()['validee'] == len(verts)
    v.filtre.setCurrentIndex(0)
    v.liste.selectAll()
    v._valider_groupe('selection', 'a_valider', confirmer=False)
    assert f.modele.chantier.compter()['validee'] == 0
    v._valider_groupe('complets', confirmer=False)
    assert f.modele.chantier.compter()['validee'] == sum(
        1 for i in LOT if f.modele.voyant(i) == 'validee')
    v.liste.selectAll()
    v._valider_groupe('selection', confirmer=False)
    assert f.modele.chantier.compter()['validee'] == 5
    # remettre plusieurs livres à valider avec le bouton du bas, qui suit la sélection
    v.liste.clearSelection()
    v.liste.item(0).setSelected(True); v.liste.item(1).setSelected(True)
    assert v.b_rouvrir.text() == 'Remettre la sélection à valider (2)' and not v.b_rouvrir.isHidden()
    monkeypatch.setattr('notilib.interface.ecran_validation.QMessageBox.question',
                        lambda *a, **k: QMessageBox.Yes)
    v.b_rouvrir.click()
    assert f.modele.chantier.compter()['validee'] == 3
    v.liste.selectAll()
    v._valider_groupe('selection', confirmer=False)
    assert f.modele.chantier.compter()['validee'] == 5

    f.nav.setCurrentRow(2)
    capture(f, '3_export')
    sortie = str(tmp_path / 'notices.xml')
    monkeypatch.setattr('notilib.interface.ecran_export.QFileDialog.getSaveFileName',
                        lambda *a, **k: (sortie, ''))
    f.export.r_toutes.setChecked(True)
    f.export._exporter()
    assert os.path.exists(sortie) and os.path.exists(sortie[:-4] + '_rapport.csv')
    assert 'ne respecte pas' not in f.export.resultat.text()
    with open(sortie, encoding='windows-1252') as fh:
        xml = fh.read()
    assert 'D. Gray-Man' in xml and xml.count('<NOTICE_GENERALE>') == 5
    assert '<PUBLICS_N>' in xml

    f.nav.setCurrentRow(3)
    capture(f, '4_reglages')
    r = f.reglages
    r.ligne('R')['prefixe'].setText('RO')
    monkeypatch.setattr('notilib.interface.ecran_reglages.QMessageBox.information', lambda *a, **k: None)
    r._enregistrer()
    assert any(f.modele.notice(i)['cote'].startswith('RO ') for i in LOT)
    # V0.2 : numéro sans mot, virgule, n° de tome dans la cote, nouvelle catégorie
    assert {'R-FAN', 'R-POL', 'R-SF', 'R-BIO'} <= {l['cle'] for l in r.lignes}
    r.ligne('M')['mot'].setCurrentText('(aucun)')
    r.ligne('M')['tome'].setCurrentIndex(1)
    r.separateur.setCurrentIndex(1)
    assert 'One Piece. 12' in r.apercu.text() and 'T. 05, La disparition' in r.apercu.text()
    r.table.selectRow(next(i for i, l in enumerate(r.lignes) if l['cle'] == 'R'))
    r._ajouter_categorie()
    nouv = r.lignes[r._ligne_choisie()]
    assert nouv['perso'] and nouv['famille'].currentData() == 'R'
    r.table.item(r._ligne_choisie(), 0).setText('Roman historique')
    nouv['prefixe'].setText('RH')
    r._enregistrer()
    rg = f.modele.reglages
    assert rg.libelle(nouv['cle']) == 'Roman historique' and rg.prefixe(nouv['cle']) == 'RH'
    assert rg.mot_tome('M') == '' and rg.tome_en_cote('M') and rg.sep_tome() == ', '
    series = [f.modele.notice(i)['title'] for i in LOT if 'T. 0' in f.modele.notice(i)['title']]
    assert series and all(re.search(r'T\. 0\d, ', t) for t in series), series
    f.modele.corriger('9782723494274', 'collno', '07')   # manga saisi à la main : n° de tome dans la cote
    assert f.modele.notice('9782723494274')['cote'] == 'M DGR 7'
    f.nav.setCurrentRow(1)
    combo = v.editeurs['cat']
    assert combo.findData(nouv['cle']) > 0 and combo.findData('R-POL') > 0
    f.nav.setCurrentRow(3)
    r.table.selectRow(next(i for i, l in enumerate(r.lignes) if l['cle'] == nouv['cle']))
    r._supprimer_categorie()
    r._enregistrer()
    assert f.modele.reglages.perso(nouv['cle']) is None

    # retirer un livre du chantier depuis la validation (touche Suppr ou clic droit)
    f.nav.setCurrentRow(1)
    v.filtre.setCurrentIndex(0)
    retire = v.liste.item(4).data(Qt.UserRole)
    v.liste.clearSelection(); v.liste.item(4).setSelected(True)
    assert v.a_retirer.isEnabled()
    v.a_retirer.trigger()
    assert retire not in f.modele.chantier.isbns() and v.liste.count() == 4
    assert f.saisie.table.rowCount() == 4 and v.isbn is not None and v.isbn != retire
    assert f.modele.chantier.compter()['total'] == 4
    f.fermer()
    capture(f, '0_accueil')
