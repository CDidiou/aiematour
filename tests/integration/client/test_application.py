"""Application Pygame : navigation entre écrans, accueil, saisie, session.

Aucune fenêtre réelle : une surface en mémoire et des doubles de session
(``fake_duel``) suffisent ; le pilote vidéo SDL « dummy » est forcé par la suite.
"""

from types import SimpleNamespace

import pytest

pygame = pytest.importorskip("pygame")

from tests.support.client.fake_duel import (
    HOTE,
    Banc,
    message,
    msg_debut,
    msg_fin,
    participant,
    salon,
)

from aiematour.client import ecrans_menu
from aiematour.client.application import Application
from aiematour.client.composants import ChampTexte
from aiematour.client.ecran_session import EcranSession
from aiematour.client.ecrans_menu import (
    DIFFICULTES,
    EcranAccueil,
    EcranSaisie,
    EcranSalons,
)
from aiematour.client.ecrans_options import (
    EcranCartes,
    EcranReglages,
    themes_disponibles,
)
from aiematour.client.layout import GameLayout
from aiematour.client.parametres_duel import MODE_CREER, MODE_REJOINDRE, MODE_SOLO
from aiematour.client.session_duel import Phase, SessionDuel
from aiematour.common.terrain import LARGEUR_TERRAIN
from aiematour.config.config_models import UserConfig


@pytest.fixture(scope="module", autouse=True)
def _pygame():
    pygame.font.init()
    pygame.display.init()  # pilote « dummy » : la souris exige le module vidéo
    yield
    pygame.display.quit()


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setattr(ecrans_menu.app_config, "save_user_config", lambda **kw: None)
    monkeypatch.setattr(Application, "recharger_preferences", lambda self: None)
    hauteur_logique = GameLayout.creer().hauteur
    graphique = SimpleNamespace(
        ecran=pygame.Surface((LARGEUR_TERRAIN, hauteur_logique)),
        surface_jeu=pygame.Surface((LARGEUR_TERRAIN, hauteur_logique)),
        polices=(pygame.font.Font(None, 22), pygame.font.Font(None, 34)),
        images={},
        ressources=SimpleNamespace(theme=None),
    )
    application = Application(graphique, None, UserConfig(), EcranAccueil)
    application.resolution.actualiser(graphique.ecran)
    return application


def clic(position):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=position)


def touche(cle, unicode="", mod=0):
    return pygame.event.Event(pygame.KEYDOWN, key=cle, unicode=unicode, mod=mod)


def taper(ecran, texte):
    for caractere in texte:
        ecran.traiter_evenements([touche(ord(caractere), caractere)])


def avancer(app, evenements=()):
    app.une_image(0.016, list(evenements))


def demarrer(app, ecran):
    app.aller_a(ecran)
    avancer(app)
    return ecran


# -- Navigation -----------------------------------------------------------------


def test_une_transition_quitte_l_ecran_courant_et_entre_dans_le_suivant():
    journal = []

    class Fictif:
        def __init__(self, nom):
            self.nom = nom

        def entrer(self):
            journal.append(("entrer", self.nom))

        def quitter(self):
            journal.append(("quitter", self.nom))

        def traiter_evenements(self, evenements):
            pass

        def mettre_a_jour(self, ecoule):
            pass

        def dessiner(self, surface):
            pass

    graphique = SimpleNamespace(
        ecran=pygame.Surface((480, 730)),
        surface_jeu=pygame.Surface((480, 730)),
        polices=None,
        images={},
        ressources=None,
    )
    application = Application(graphique, None, UserConfig(), lambda a: Fictif("acc"))
    application.aller_a(Fictif("a"))
    application.une_image(0.0, [])
    application.aller_a(Fictif("b"))
    application.une_image(0.0, [])

    assert journal == [("entrer", "a"), ("quitter", "a"), ("entrer", "b")]


# -- Accueil ----------------------------------------------------------------------


def test_l_accueil_se_dessine_et_ses_boutons_ouvrent_les_ecrans(app):
    accueil = demarrer(app, EcranAccueil(app))
    libelles = [b.libelle for b in accueil.boutons]
    assert libelles == [
        "JOUER",
        "DUEL EN RÉSEAU LOCAL",
        "CARTES",
        "RÉGLAGES",
        "QUITTER",
    ]
    assert all(b.actif for b in accueil.boutons)

    attendus = (
        (0, EcranSaisie, MODE_SOLO),
        (1, EcranSalons, None),
        (2, EcranCartes, None),
        (3, EcranReglages, None),
    )
    for rang, type_ecran, mode in attendus:
        accueil.traiter_evenements([clic(accueil.boutons[rang].zone.center)])
        assert isinstance(app._suivant, type_ecran)
        if mode is not None:
            assert app._suivant.mode == mode
        app._suivant = None


def test_le_clavier_navigue_dans_l_accueil(app):
    accueil = demarrer(app, EcranAccueil(app))
    for _ in range(4):  # JOUER -> ... -> QUITTER
        accueil.traiter_evenements([touche(pygame.K_DOWN)])
    assert accueil.boutons[accueil._selection].libelle == "QUITTER"
    accueil.traiter_evenements([touche(pygame.K_DOWN)])
    assert accueil.boutons[accueil._selection].libelle == "JOUER"  # boucle

    accueil.traiter_evenements([touche(pygame.K_UP), touche(pygame.K_RETURN)])
    assert not app.en_cours


def test_fermer_la_fenetre_quitte_l_application(app):
    accueil = demarrer(app, EcranAccueil(app))
    accueil.traiter_evenements([pygame.event.Event(pygame.QUIT)])
    assert not app.en_cours


# -- Saisie -----------------------------------------------------------------------


def test_la_saisie_solo_propose_les_coordonnees_par_defaut(app):
    saisie = demarrer(app, EcranSaisie(app, MODE_SOLO))
    assert saisie.hote.valeur == "127.0.0.1"
    assert saisie.port.valeur == "8766"
    assert saisie.code_difficulte == "normal"


def test_l_accueil_des_salons_propose_creer_ou_rejoindre(app):
    salons = demarrer(app, EcranSalons(app))
    assert [b.libelle for b in salons.boutons] == [
        "CRÉER UN SALON",
        "REJOINDRE UN SALON",
        "RETOUR",
    ]
    salons.traiter_evenements([clic(salons.boutons[0].zone.center)])
    assert isinstance(app._suivant, EcranSaisie) and app._suivant.mode == MODE_CREER

    app._suivant = None
    salons.traiter_evenements([clic(salons.boutons[1].zone.center)])
    assert isinstance(app._suivant, EcranSaisie)
    assert app._suivant.mode == MODE_REJOINDRE

    app._suivant = None
    salons.traiter_evenements([clic(salons.boutons[2].zone.center)])
    assert isinstance(app._suivant, EcranAccueil)
    app._suivant = None
    salons.traiter_evenements([touche(pygame.K_ESCAPE)])
    assert isinstance(app._suivant, EcranAccueil)
    avancer(app)


def test_le_clavier_ouvre_les_choix_de_l_accueil_des_salons(app):
    salons = demarrer(app, EcranSalons(app))
    salons.traiter_evenements([touche(pygame.K_DOWN), touche(pygame.K_RETURN)])
    assert app._suivant.mode == MODE_REJOINDRE


def test_la_saisie_creer_n_a_pas_de_code_de_salon(app):
    saisie = demarrer(app, EcranSaisie(app, MODE_CREER))
    assert saisie.salon is None
    assert saisie.hote is not None and saisie.port.valeur == "8765"
    avancer(app)


def test_la_saisie_rejoindre_propose_un_code_de_salon_facultatif(app):
    saisie = demarrer(app, EcranSaisie(app, MODE_REJOINDRE))
    assert saisie.salon is not None and saisie.salon.valeur == ""
    avancer(app)


def test_le_clavier_edite_les_champs_et_le_port_n_accepte_que_des_chiffres(app):
    saisie = demarrer(app, EcranSaisie(app, MODE_SOLO))
    taper(saisie, "Alice")
    assert saisie.pseudo.valeur == "Alice"
    saisie.traiter_evenements([touche(pygame.K_BACKSPACE)])
    assert saisie.pseudo.valeur == "Alic"

    saisie.traiter_evenements([touche(pygame.K_TAB), touche(pygame.K_TAB)])
    saisie.traiter_evenements([touche(pygame.K_END)] + [touche(pygame.K_BACKSPACE)] * 4)
    taper(saisie, "80a8")
    assert saisie.port.valeur == "808"

    saisie.traiter_evenements([touche(pygame.K_TAB, mod=pygame.KMOD_SHIFT)])
    assert saisie._focus == 1  # Maj+Tab remonte au champ précédent


def test_un_clic_donne_le_focus_au_champ(app):
    saisie = demarrer(app, EcranSaisie(app, MODE_SOLO))
    saisie.traiter_evenements([clic(saisie.port.zone.center)])
    assert saisie._focus == 2


def test_le_collage_insere_la_premiere_ligne_du_presse_papiers(monkeypatch):
    monkeypatch.setattr(
        "aiematour.client.composants.lire_presse_papiers",
        lambda: "192.168.1.20\nsecond",
    )
    champ = ChampTexte("Adresse", "", pygame.Rect(0, 0, 200, 40))
    champ.traiter_touche(touche(pygame.K_v, mod=pygame.KMOD_CTRL))
    assert champ.valeur == "192.168.1.20"


def test_une_saisie_invalide_affiche_l_erreur_sans_ouvrir_de_session(app):
    appels = []
    saisie = demarrer(
        app, EcranSaisie(app, MODE_SOLO, fabrique_session=lambda *a: appels.append(a))
    )

    saisie.valider()  # pseudo vide

    assert "pseudo" in saisie.erreur.lower()
    assert appels == [] and app._suivant is None
    avancer(app)  # l'erreur se dessine


def test_une_saisie_valide_ouvre_la_session_et_memorise(app, monkeypatch):
    enregistre = {}
    monkeypatch.setattr(
        ecrans_menu.app_config, "save_user_config", lambda **kw: enregistre.update(kw)
    )
    banc = Banc(
        lambda b: SessionDuel.solo(
            "Alice",
            "10.0.0.2",
            9000,
            fabrique_liaison=b.fabrique_liaison,
            fabrique_partie=b.fabrique_partie,
        )
    )
    appels = []

    def fabrique(*args, **options):
        appels.append(args)
        return banc.session

    saisie = demarrer(app, EcranSaisie(app, MODE_SOLO, fabrique_session=fabrique))
    taper(saisie, "Alice")
    saisie.hote.valeur, saisie.hote.curseur = "10.0.0.2", 8
    saisie.port.valeur = "9000"
    saisie.traiter_evenements([clic(saisie.boutons[0].zone.center)])  # difficulté
    assert saisie.code_difficulte == "difficile"

    saisie.traiter_evenements([touche(pygame.K_RETURN)])

    assert appels[0][:5] == (MODE_SOLO, "Alice", "10.0.0.2", 9000, "difficile")
    assert enregistre == {
        "pseudo": "Alice",
        "solo_address": "10.0.0.2",
        "solo_port": 9000,
        "difficulty": "difficile",
    }
    assert isinstance(app._suivant, EcranSession)
    app._suivant.session.fermer()


def _saisie_valide_duel(app, monkeypatch, mode, code=""):
    enregistre = {}
    monkeypatch.setattr(
        ecrans_menu.app_config, "save_user_config", lambda **kw: enregistre.update(kw)
    )
    banc = Banc(
        lambda b: SessionDuel.creer(
            "Alice",
            "10.0.0.2",
            9000,
            fabrique_liaison=b.fabrique_liaison,
            fabrique_partie=b.fabrique_partie,
        )
    )
    appels = []

    def fabrique(*args, **options):
        appels.append((args, options))
        return banc.session

    saisie = demarrer(app, EcranSaisie(app, mode, fabrique_session=fabrique))
    taper(saisie, "Alice")
    saisie.hote.valeur, saisie.hote.curseur = "10.0.0.2", 8
    saisie.port.valeur = "9000"
    if saisie.salon is not None:
        saisie.salon.valeur = code
    saisie.traiter_evenements([touche(pygame.K_RETURN)])
    return appels, enregistre


def test_une_saisie_creer_valide_ouvre_la_session_et_memorise(app, monkeypatch):
    appels, enregistre = _saisie_valide_duel(app, monkeypatch, MODE_CREER)

    args, options = appels[0]
    assert args[:4] == (MODE_CREER, "Alice", "10.0.0.2", 9000)
    assert options == {"salon": None}
    assert enregistre == {"pseudo": "Alice", "address": "10.0.0.2", "port": 9000}
    assert isinstance(app._suivant, EcranSession)
    app._suivant.session.fermer()


def test_une_saisie_rejoindre_transmet_le_code_en_majuscules(app, monkeypatch):
    appels, _ = _saisie_valide_duel(app, monkeypatch, MODE_REJOINDRE, " k7m2p ")

    args, options = appels[0]
    assert args[:4] == (MODE_REJOINDRE, "Alice", "10.0.0.2", 9000)
    assert options == {"salon": "K7M2P"}
    app._suivant.session.fermer()


def test_une_saisie_rejoindre_sans_code_ouvre_le_choix_dans_la_liste(app, monkeypatch):
    appels, _ = _saisie_valide_duel(app, monkeypatch, MODE_REJOINDRE, "")

    assert appels[0][1] == {"salon": None}
    app._suivant.session.fermer()


def test_un_code_de_salon_invalide_est_signale_sans_ouvrir_de_session(app):
    appels = []
    saisie = demarrer(
        app,
        EcranSaisie(
            app, MODE_REJOINDRE, fabrique_session=lambda *a, **k: appels.append(a)
        ),
    )
    taper(saisie, "Alice")
    saisie.hote.valeur = "10.0.0.2"
    saisie.salon.valeur = "AB CD!"

    saisie.valider()

    assert "code" in saisie.erreur.lower()
    assert appels == [] and app._suivant is None


def test_la_difficulte_fait_le_tour_de_la_liste(app):
    saisie = demarrer(app, EcranSaisie(app, MODE_SOLO))
    for _ in DIFFICULTES:
        saisie._changer_difficulte()
    assert saisie.code_difficulte == "normal"


def test_echap_et_annuler_reviennent_a_l_accueil(app):
    saisie = demarrer(app, EcranSaisie(app, MODE_REJOINDRE))
    saisie.traiter_evenements([touche(pygame.K_ESCAPE)])
    assert isinstance(app._suivant, EcranAccueil)

    app._suivant = None
    saisie.traiter_evenements([clic(saisie.boutons[-1].zone.center)])
    assert isinstance(app._suivant, EcranAccueil)


# -- Session ----------------------------------------------------------------------


def _session_solo():
    banc = Banc(
        lambda b: SessionDuel.solo(
            "Alice",
            "127.0.0.1",
            8766,
            fabrique_liaison=b.fabrique_liaison,
            fabrique_partie=b.fabrique_partie,
        )
    )
    return banc


def _ecran_session(app, banc):
    sorties = []
    ecran = EcranSession(
        banc.session,
        ecran_fenetre=app.ecran_fenetre,
        polices=app.polices,
        images={},
        ressources=SimpleNamespace(theme=SimpleNamespace(sons={})),
        resolution=app.resolution,
        retour_menu=lambda: sorties.append("menu"),
        fermer_application=lambda: sorties.append("fermer"),
    )
    return ecran, sorties


def test_la_session_solo_s_affiche_dans_la_fenetre_de_l_application(app):
    banc = _session_solo()
    ecran, _ = _ecran_session(app, banc)
    demarrer(app, ecran)
    banc.liaison.connecter(HOTE)
    banc.liaison.recoit(
        message("salon", {"salon": salon([participant("Alice", HOTE)], mode="solo")})
    )
    avancer(app)
    avancer(app)

    assert banc.session.phase is Phase.SALON
    libelles = [b.libelle for b in ecran._boutons]
    assert libelles == ["Jouer", "Quitter le salon"]


def test_apres_une_partie_solo_on_revient_au_salon_sans_quitter_l_ecran(app):
    banc = _session_solo()
    ecran, sorties = _ecran_session(app, banc)
    demarrer(app, ecran)
    banc.liaison.connecter(HOTE)
    banc.liaison.recoit(
        message("salon", {"salon": salon([participant("Alice", HOTE)], mode="solo")})
    )
    avancer(app)
    avancer(app)
    banc.liaison.recoit(msg_debut(), msg_fin())
    banc.session.mettre_a_jour(0.01)
    banc.session.quitter_partie()
    avancer(app)

    assert banc.session.phase is Phase.SALON
    assert sorties == []


def test_quitter_le_salon_puis_retour_au_menu(app):
    banc = _session_solo()
    ecran, sorties = _ecran_session(app, banc)
    demarrer(app, ecran)
    banc.liaison.connecter(HOTE)
    banc.liaison.recoit(
        message("salon", {"salon": salon([participant("Alice", HOTE)], mode="solo")})
    )
    avancer(app)
    avancer(app)
    quitter = next(b for b in ecran._boutons if b.libelle == "Quitter le salon")

    ecran.traiter_evenements([clic(quitter.zone.center)])
    assert banc.session.phase is Phase.FERMEE
    avancer(app)
    retour = next(b for b in ecran._boutons if b.libelle == "Retour au menu")
    ecran.traiter_evenements([clic(retour.zone.center)])

    assert sorties == ["menu"]


def test_fermer_la_fenetre_pendant_une_session_demande_la_fermeture(app):
    banc = _session_solo()
    ecran, sorties = _ecran_session(app, banc)
    ecran.traiter_evenements([pygame.event.Event(pygame.QUIT)])
    assert sorties == ["fermer"]


def test_quitter_l_ecran_ferme_la_session(app):
    banc = _session_solo()
    ecran, _ = _ecran_session(app, banc)
    ecran.quitter()
    assert banc.session.phase is Phase.FERMEE


# -- Cartes -------------------------------------------------------------------------


def test_le_catalogue_affiche_les_six_personnages_sans_image(app):
    cartes = demarrer(app, EcranCartes(app))
    zones = [cartes.zone_carte(i) for i in range(6)]
    assert len({z.topleft for z in zones}) == 6
    assert all(app.ecran_fenetre.get_rect().contains(z) for z in zones)
    assert not any(
        a.colliderect(b) for i, a in enumerate(zones) for b in zones[i + 1 :]
    )


def test_le_catalogue_prepare_les_portraits_a_la_taille_des_cartes(app):
    app.images["Golem"] = pygame.Surface((300, 200))
    cartes = demarrer(app, EcranCartes(app))
    assert max(cartes._portraits["Golem"].get_size()) == 76
    assert "Ninja" not in cartes._portraits  # image absente : pastille de repli


def test_le_catalogue_se_ferme_par_le_bouton_ou_le_clavier(app):
    cartes = demarrer(app, EcranCartes(app))
    cartes.traiter_evenements([clic(cartes.boutons[0].zone.center)])
    assert isinstance(app._suivant, EcranAccueil)

    app._suivant = None
    cartes.traiter_evenements([touche(pygame.K_ESCAPE)])
    assert isinstance(app._suivant, EcranAccueil)


# -- Réglages ----------------------------------------------------------------------


def test_les_reglages_listent_les_themes_installes(tmp_path):
    (tmp_path / "themes").mkdir()
    for nom in ("classic", "sombre"):
        (tmp_path / "themes" / f"{nom}.toml").write_text("")
    assert themes_disponibles(tmp_path, "classic") == ["classic", "sombre"]
    assert themes_disponibles(tmp_path, "perso") == ["classic", "perso", "sombre"]
    assert themes_disponibles(None, "classic") == ["classic"]


def test_un_seul_theme_desactive_le_choix_du_theme(app):
    reglages = demarrer(app, EcranReglages(app))
    assert reglages.theme == "classic"
    assert not reglages._bouton_theme.actif


def test_les_reglages_changent_difficulte_et_enregistrent(app, monkeypatch):
    enregistre = {}
    monkeypatch.setattr(
        "aiematour.client.ecrans_options.app_config.save_user_config",
        lambda **kw: enregistre.update(kw),
    )
    reglages = demarrer(app, EcranReglages(app))
    assert reglages.code_difficulte == "normal"
    reglages.traiter_evenements([clic(reglages._bouton_difficulte.zone.center)])
    assert reglages.code_difficulte == "difficile"

    enregistrer = next(b for b in reglages.boutons if b.libelle == "ENREGISTRER")
    reglages.traiter_evenements([clic(enregistrer.zone.center)])

    assert enregistre == {
        "theme": "classic",
        "difficulty": "difficile",
        "server": "local",
    }
    assert "Préférences enregistrées" in reglages.message
    assert reglages._bouton_fermer.libelle == "RETOUR"
    avancer(app)  # le message se dessine


def test_un_enregistrement_impossible_affiche_l_erreur(app, monkeypatch):
    def echec(**kw):
        raise OSError("disque plein")

    monkeypatch.setattr(
        "aiematour.client.ecrans_options.app_config.save_user_config", echec
    )
    reglages = demarrer(app, EcranReglages(app))
    reglages.enregistrer()

    assert reglages.erreur and "disque plein" in reglages.message
    assert reglages._bouton_fermer.libelle == "ANNULER"


def test_annuler_les_reglages_revient_a_l_accueil_sans_enregistrer(app, monkeypatch):
    monkeypatch.setattr(
        "aiematour.client.ecrans_options.app_config.save_user_config",
        lambda **kw: pytest.fail("rien ne doit être enregistré"),
    )
    reglages = demarrer(app, EcranReglages(app))
    reglages.traiter_evenements([touche(pygame.K_ESCAPE)])
    assert isinstance(app._suivant, EcranAccueil)
