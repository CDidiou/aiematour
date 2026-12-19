"""Contrôles Pygame et boucle du jeu : ils ne parlent qu'à un ``PartieClient``."""

from types import SimpleNamespace

import pytest

pygame = pytest.importorskip("pygame")

from tests.support.client.fake_game import PartieClientFactice, vue_minimale

from aiematour.client.controls import traiter_evenements
from aiematour.client.display import rectangle_carte
from aiematour.client.game import executer_boucle, selectionner_regles, son_de_fin
from aiematour.client.local_game import PartieLocale
from aiematour.common.camp import Camp
from aiematour.common.characters import PERSONNAGES
from aiematour.common.terrain import HAUTEUR_PANNEAU, HAUTEUR_TERRAIN, LARGEUR_TERRAIN
from aiematour.server.engine.rules import NIVEAUX, REGLES_CHEAT, REGLES_NORMAL


@pytest.mark.parametrize("difficulte", list(NIVEAUX))
def test_selectionner_regles_retourne_le_profil_demande(difficulte):
    config = SimpleNamespace(game=SimpleNamespace(cheat=False))

    assert selectionner_regles(difficulte, config) is NIVEAUX[difficulte]


def test_selectionner_regles_utilise_normal_si_niveau_inconnu():
    config = SimpleNamespace(game=SimpleNamespace(cheat=False))

    assert selectionner_regles("inconnu", config) is REGLES_NORMAL


def test_selectionner_regles_active_le_mode_triche():
    config = SimpleNamespace(game=SimpleNamespace(cheat=True))

    assert selectionner_regles("facile", config) is REGLES_CHEAT


def clic(x, y):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(x, y))


def touche(cle, mod=0):
    return pygame.event.Event(pygame.KEYDOWN, key=cle, mod=mod)


# Un contrôleur sans fenêtre : l'écran réel ne sert qu'au redimensionnement.
RESOLUTION = SimpleNamespace(
    souris=lambda position: position, actualiser=lambda ecran: None
)


def client_connecte():
    client = PartieClientFactice()
    client.mettre_a_jour(0.05)  # connexion établie : les poses partent
    return client


def traiter(evenements, client=None, choisi=0, **options):
    client = client or client_connecte()
    return client, traiter_evenements(
        evenements, client, RESOLUTION, choisi, None, **options
    )


def test_touche_numerique_change_le_personnage_selectionne():
    client, (en_cours, choisi, _) = traiter([touche(pygame.K_2)])

    assert en_cours is True
    assert choisi == 1
    assert client.poses_envoyees == []


def test_echap_et_fermeture_de_la_fenetre_demandent_la_sortie():
    for evenement in (touche(pygame.K_ESCAPE), pygame.event.Event(pygame.QUIT)):
        _, (en_cours, choisi, _) = traiter([evenement])

        assert en_cours is False
        assert choisi == 0


def test_un_clic_sur_le_terrain_envoie_la_pose_du_personnage_choisi():
    client, (en_cours, choisi, _) = traiter([touche(pygame.K_3), clic(100, 450)])

    assert en_cours is True
    assert client.poses_envoyees == [(PERSONNAGES[2].nom, 100, 450)]
    assert choisi == 2


def test_un_clic_sur_une_carte_selectionne_sans_poser():
    centre = rectangle_carte(4).center
    client, (_, choisi, _) = traiter([clic(*centre)])

    assert choisi == 4
    assert client.poses_envoyees == []


def test_un_clic_hors_de_la_zone_de_jeu_ne_pose_rien():
    client = client_connecte()
    hors_zone = SimpleNamespace(souris=lambda position: None)

    traiter_evenements([clic(5, 5)], client, hors_zone, 0, None)

    assert client.poses_envoyees == []


def test_la_validite_du_placement_n_est_pas_jugee_par_le_controleur():
    # Position absurde : c'est au jeu de la refuser, le contrôleur la transmet.
    client, _ = traiter([clic(100, 300)])

    assert client.poses_envoyees == [(PERSONNAGES[0].nom, 100, 300)]


def test_la_touche_p_bascule_l_affichage_des_portees():
    _, (_, _, afficher) = traiter([touche(pygame.K_p)], afficher_portee=True)

    assert afficher is False


# Pas de pause ni de relance dans le solo : ces touches ne font rien.


@pytest.mark.parametrize(
    "evenement",
    [touche(pygame.K_SPACE), touche(pygame.K_p, pygame.KMOD_CTRL)],
    ids=["espace", "ctrl+p"],
)
def test_espace_ne_relance_rien_et_ctrl_p_ne_met_pas_en_pause(evenement):
    client, (en_cours, choisi, _) = traiter([evenement], afficher_portee=False)

    assert (en_cours, choisi) == (True, 0)
    assert client.poses_envoyees == []


# ----------------------------------------------------------------------
# Son de fin de partie : une seule fois, au changement d'issue
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("avant", "apres", "attendu"),
    [
        (None, "en_cours", None),
        ("en_cours", "victoire", "victoire"),
        ("en_cours", "defaite", "defaite"),
        ("en_cours", "egalite", None),
        ("victoire", "victoire", None),  # déjà joué : pas de répétition à 60 fps
        (None, "victoire", "victoire"),
    ],
)
def test_son_de_fin(avant, apres, attendu):
    assert son_de_fin(avant, apres) == attendu


# ----------------------------------------------------------------------
# Boucle : événements, mise à jour du client, rendu, sans moteur ni serveur
# ----------------------------------------------------------------------


class ClientQuiQuitte(PartieClientFactice):
    """Faux client qui demande la fermeture de la fenêtre à la n-ième image."""

    def __init__(self, images_avant_de_quitter, **kw):
        super().__init__(**kw)
        self.mises_a_jour = 0
        self._limite = images_avant_de_quitter
        super().mettre_a_jour(
            0.05
        )  # déjà connecté : les poses sont acceptées dès la 1re image

    def mettre_a_jour(self, ecoule):
        self.mises_a_jour += 1
        assert ecoule >= 0
        super().mettre_a_jour(ecoule)
        if self.mises_a_jour == self._limite:
            pygame.event.post(pygame.event.Event(pygame.QUIT))


@pytest.fixture
def fenetre():
    pygame.init()
    pygame.font.init()
    hauteur = HAUTEUR_TERRAIN + HAUTEUR_PANNEAU
    ecran = pygame.display.set_mode((LARGEUR_TERRAIN, hauteur))
    yield (
        ecran,
        pygame.Surface((LARGEUR_TERRAIN, hauteur)),
        (pygame.font.Font(None, 16), pygame.font.Font(None, 36)),
    )
    pygame.quit()


RESSOURCES = SimpleNamespace(theme=SimpleNamespace(sons={}))


def lancer(fenetre, client):
    ecran, surface, polices = fenetre
    # Garde-fou : une boucle qui ne rend plus la main fait échouer le test au lieu de le bloquer.
    pygame.time.set_timer(pygame.QUIT, 2000, loops=1)
    executer_boucle(ecran, surface, polices, {}, client, RESSOURCES)


def test_la_boucle_fait_vivre_le_client_a_chaque_image_puis_s_arrete(fenetre):
    client = ClientQuiQuitte(4)

    lancer(fenetre, client)

    assert client.mises_a_jour == 5  # la fermeture demandée à la 4e est vue à la 5e


def test_la_boucle_transmet_les_clics_au_client(fenetre):
    pygame.event.clear()
    pygame.event.post(clic(100, 450))
    client = ClientQuiQuitte(3)

    lancer(fenetre, client)

    assert client.poses_envoyees == [("Golem", 100, 450)]


def test_la_boucle_ne_bloque_pas_tant_que_la_partie_n_a_pas_de_vue(fenetre):
    class SansVue(ClientQuiQuitte):
        def vue(self):
            return None

    client = SansVue(3)

    lancer(fenetre, client)  # ne s'attend pas à une vue et ne plante pas

    assert client.mises_a_jour == 4  # même cadence qu'avec une vue


def test_la_boucle_sait_afficher_un_refus_du_jeu(fenetre):
    pygame.event.clear()
    client = ClientQuiQuitte(4, vue=vue_minimale(energie=0.0))
    pygame.event.post(clic(100, 450))

    lancer(fenetre, client)  # le refus « energie_insuffisante » est dessiné sans erreur

    assert client.poses_envoyees == [("Golem", 100, 450)]


def test_le_solo_v1_joue_par_la_vraie_boucle_sur_le_chemin_local(fenetre):
    """Non-régression : clic -> pose -> tick du moteur local -> vue dessinée, sans réseau."""

    class SoloQuiQuitte(PartieLocale):
        mises_a_jour = 0

        def mettre_a_jour(self, ecoule):
            super().mettre_a_jour(ecoule)
            SoloQuiQuitte.mises_a_jour += 1
            if SoloQuiQuitte.mises_a_jour == 20:  # ~0,3 s : plusieurs ticks à 20 Hz
                pygame.event.post(pygame.event.Event(pygame.QUIT))

    pygame.event.clear()
    pygame.event.post(clic(100, 450))
    client = SoloQuiQuitte("normal", REGLES_NORMAL, seed=1)
    try:
        lancer(fenetre, client)
        vue = client.vue()
    finally:
        client.fermer()

    assert [s.nom for s in vue.soldats] == [PERSONNAGES[0].nom]
    assert vue.soldats[0].camp is vue.mon_camp


def test_un_clic_du_camp_b_est_converti_dans_le_repere_absolu():
    client = client_connecte()
    traiter_evenements(
        [clic(100, 150)], client, RESOLUTION, 0, None, mon_camp=Camp.B
    )
    assert client.poses_envoyees == [(PERSONNAGES[0].nom, 379, 449)]
