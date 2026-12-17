"""Lancement de l'interface."""
import os
import sys

from PySide6.QtCore import QCoreApplication, QLocale, QSettings, QTranslator, QLibraryInfo
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from . import theme
from .fenetre import NOM, Fenetre


def main():
    QCoreApplication.setOrganizationName('Notilib')
    QCoreApplication.setApplicationName(NOM)
    app = QApplication.instance() or QApplication(sys.argv)
    theme.appliquer(app, QSettings().value('apparence', 'sombre'))
    app.setWindowIcon(QIcon(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                         'donnees', 'notilib.png')))
    # boutons standard (Oui, Non, Annuler…) en français
    tr = QTranslator(app)
    if tr.load(QLocale('fr_FR'), 'qtbase', '_', QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(tr)
    f = Fenetre()
    f.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
