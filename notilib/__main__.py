"""Sans argument : ouvre le logiciel. Avec une commande : ligne de commande.

  python -m notilib ajouter  mon_lot.chantier isbn.txt
  python -m notilib chercher mon_lot.chantier
  python -m notilib exporter mon_lot.chantier sortie/notices
"""
import argparse
import os
import sys

from .moteur.assemblage import assembler_lot
from .moteur.chantier import Chantier
from .moteur.export import ecrire_rapport, ecrire_xml
from .moteur.recherche import chercher


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        from .interface.app import main as interface
        return interface()
    ap = argparse.ArgumentParser(prog='notilib', description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    a = sp.add_parser('ajouter'); a.add_argument('chantier'); a.add_argument('fichier')
    c = sp.add_parser('chercher'); c.add_argument('chantier'); c.add_argument('--duree', type=int)
    e = sp.add_parser('exporter'); e.add_argument('chantier'); e.add_argument('sortie')
    e.add_argument('--validees-seulement', action='store_true')
    args = ap.parse_args(argv)
    ch = Chantier(args.chantier)
    if args.cmd == 'ajouter':
        with open(args.fichier, encoding='utf-8-sig', errors='replace') as fh:
            ajoutes, rejets, doublons = ch.ajouter(fh.read())
        print('%d ISBN ajoutés, %d illisibles, %d doublons' % (len(ajoutes), len(rejets), len(doublons)))
        for n, brut in rejets:
            print('  ligne %d illisible : %s' % (n, brut))
    elif args.cmd == 'chercher':
        def progres(fait, total, isbn):
            print('\r%d / %d' % (fait, total), end='', flush=True)
        fait, erreur = chercher(ch, progres=progres, duree=args.duree)
        print()
        if erreur:
            print(erreur); return 1
        reste = len(ch.isbns(recherche='a_faire'))
        print('TERMINÉ' if not reste else 'INCOMPLET : %d ISBN restent à chercher' % reste)
    elif args.cmd == 'exporter':
        isbns = ch.isbns(validation='validee') if args.validees_seulement else ch.isbns()
        notices, absents = assembler_lot(isbns, ch.reponses(), ch.reglages(), ch.choix())
        os.makedirs(os.path.dirname(os.path.abspath(args.sortie)), exist_ok=True)
        erreurs = ecrire_xml(notices, args.sortie + '.xml')
        ecrire_rapport(notices, absents, args.sortie + '_rapport.csv')
        print('%d notices, %d ISBN sans notice' % (len(notices), len(absents)))
        if erreurs:
            print('ATTENTION, fichier non conforme à la structure MémoNotices de BCDI :', *erreurs[:5], sep='\n  ')
            return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
