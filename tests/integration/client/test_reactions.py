"""Réactions : deux emoji autorisés et deux cases fixes cliquables."""

from types import SimpleNamespace

import pytest

pygame = pytest.importorskip("pygame")

from pydantic import ValidationError
from tests.support.client.fake_duel import (
    HOTE,
    INVITE,
    msg_debut,
    msg_salon,
    msg_snapshot,
    participant,
    second_au_salon,
)

from aiematour.client import ecran_session
from aiematour.client.ecran_session import (
    LIBELLES_REACTIONS,
    EcranSession,
    GeometrieReactions,
)
from aiematour.client.effets import DUREE_EFFET_S, Origine
from aiematour.client.layout import GameLayout
from aiematour.client.rendering.emoji import NOMS_IMAGES_REACTIONS
from aiematour.client.session_duel import Phase
from aiematour.common.messages import ReactionPayload
from aiematour.common.reactions import REACTIONS

LAYOUT = GameLayout.creer()
LARGEUR = LAYOUT.largeur
DEUX = [participant("Alice", HOTE), participant("Bob", INVITE, camp="B")]


@pytest.fixture(scope="module", autouse=True)
def _pygame():
    pygame.font.init()
    pygame.display.init()  # la souris de l'écran de session en a besoin
    yield


def en_partie():
    banc = second_au_salon()
    banc.liaison.recoit(msg_salon(DEUX, statut="en_cours"), msg_debut(), msg_snapshot())
    banc.avancer()
    assert banc.session.phase is Phase.PARTIE
    return banc


def clic(position):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=position)


def logique(zone, local):
    """Position de l'écran logique qui correspond à ``local`` dans ``zone``."""
    return (zone.x + local[0], zone.y + local[1])


def position_case(index):
    """Centre d'une case de réaction, en coordonnées logiques."""
    case = GeometrieReactions(LAYOUT.identite_basse.width).case(index)
    return logique(LAYOUT.identite_basse, case.center)


class RessourcesFactices:
    """Ressources du thème : la police d'emoji est demandée par son nom de thème."""

    def __init__(self, images=()):
        self.theme = SimpleNamespace(
            sons={}, images={nom: f"{nom}.png" for nom in images}
        )
        self.polices_demandees = []
        self.images_demandees = []

    def image(self, nom):
        self.images_demandees.append(nom)
        surface = pygame.Surface((128, 128), pygame.SRCALPHA)
        surface.fill((255, 0, 0, 255))
        return surface

    def police(self, nom, taille):
        self.polices_demandees.append((nom, taille))
        return pygame.font.Font(None, taille)


def ecran_de(banc, ressources=None):
    # La souris est déjà en coordonnées logiques : ``Resolution.souris`` a sa
    # propre suite de tests.
    resolution = SimpleNamespace(souris=lambda position: position)
    return EcranSession(
        banc.session,
        ecran_fenetre=pygame.Surface((LAYOUT.largeur, LAYOUT.hauteur)),
        polices=(pygame.font.Font(None, 22), pygame.font.Font(None, 34)),
        images={},
        ressources=ressources or RessourcesFactices(),
        resolution=resolution,
        retour_menu=lambda: None,
        fermer_application=lambda: None,
    )


# -- Une seule liste, partout ---------------------------------------------------


def test_les_emoji_sont_distincts_et_au_nombre_de_deux():
    assert REACTIONS == ("😂", "😡")
    assert len(REACTIONS) == len(set(REACTIONS)) == 2


def test_chaque_emoji_a_un_libelle_de_repli_dans_le_meme_ordre():
    assert tuple(LIBELLES_REACTIONS) == REACTIONS


@pytest.mark.parametrize("reaction", REACTIONS)
def test_le_protocole_accepte_chaque_emoji(reaction):
    assert ReactionPayload.model_validate({"reaction": reaction}).reaction == reaction


def test_le_protocole_refuse_un_emoji_hors_liste():
    with pytest.raises(ValidationError):
        ReactionPayload.model_validate({"reaction": "👍"})


@pytest.mark.parametrize("reaction", REACTIONS)
def test_la_session_envoie_chaque_emoji(reaction):
    banc = en_partie()

    assert banc.session.envoyer_reaction(reaction) is True

    type_message, payload, enveloppe = banc.liaison.envoyes[-1]
    assert (type_message, payload) == ("reaction", {"reaction": reaction})
    assert enveloppe["partie_id"]


def test_la_session_refuse_un_emoji_hors_liste():
    banc = en_partie()

    assert banc.session.envoyer_reaction("👍") is False
    assert "reaction" not in banc.liaison.types_envoyes()


# -- Géométrie des deux cases dans l'identité basse ----------------------------


def test_les_deux_cases_sont_dans_l_identite_basse_et_ne_se_chevauchent_pas():
    geometrie = GeometrieReactions(LAYOUT.identite_basse.width)
    zones = [geometrie.case(index) for index in range(2)]
    local = pygame.Rect(0, 0, *LAYOUT.identite_basse.size)

    assert all(local.contains(zone) for zone in zones)
    assert not zones[0].colliderect(zones[1])


@pytest.mark.parametrize("index", [0, 1])
def test_le_centre_d_une_case_designe_cette_case(index):
    geometrie = GeometrieReactions(LAYOUT.identite_basse.width)

    assert geometrie.index_a(geometrie.case(index).center) == index


def test_hors_des_cases_aucun_emoji_n_est_designe():
    geometrie = GeometrieReactions(LAYOUT.identite_basse.width)

    assert geometrie.index_a((0, 0)) is None


# -- Clic, en coordonnées logiques ---------------------------------------------


@pytest.mark.parametrize("index", [0, 1])
def test_cliquer_une_case_envoie_la_reaction(index):
    banc = en_partie()
    ecran = ecran_de(banc)

    restants = ecran._traiter_reactions([clic(position_case(index))])

    assert restants == []
    assert banc.liaison.envoyes[-1][1] == {"reaction": REACTIONS[index]}


@pytest.mark.parametrize("zone", ["identite_haute", "terrain", "energie", "cartes"])
def test_le_meme_point_local_dans_une_autre_zone_ne_declenche_rien(zone):
    # Les cases sont dans l'identité basse : le même point local, repris dans une
    # autre zone, n'est pas une case. Ce test échoue si un clic est lu sans
    # passer par le repère de sa zone.
    banc = en_partie()
    ecran = ecran_de(banc)
    geometrie = GeometrieReactions(LAYOUT.identite_basse.width)
    dehors = clic(logique(getattr(LAYOUT, zone), geometrie.case(0).center))

    assert ecran._traiter_reactions([dehors]) == [dehors]
    assert "reaction" not in banc.liaison.types_envoyes()


def test_cliquer_ailleurs_laisse_passer_le_clic():
    ecran = ecran_de(en_partie())
    dehors = clic(logique(LAYOUT.terrain, (10, 10)))

    assert ecran._traiter_reactions([dehors]) == [dehors]


def test_une_seule_reaction_par_seconde():
    banc = en_partie()
    ecran = ecran_de(banc)

    for _ in range(2):
        ecran._traiter_reactions([clic(position_case(0))])
        ecran._traiter_reactions([clic(position_case(1))])

    assert banc.liaison.types_envoyes().count("reaction") == 1
    assert ecran_session.DELAI_ENTRE_REACTIONS_S == 1.0


def test_une_reaction_est_de_nouveau_possible_apres_une_seconde():
    banc = en_partie()
    ecran = ecran_de(banc)

    ecran._traiter_reactions([clic(position_case(0))])
    ecran.mettre_a_jour(1.0)
    ecran._traiter_reactions([clic(position_case(1))])

    assert banc.liaison.types_envoyes().count("reaction") == 2


# -- Effets : une réaction devient un effet sur le terrain ----------------------


def test_envoyer_une_reaction_cree_un_effet_de_mon_camp():
    ecran = ecran_de(en_partie())

    ecran._traiter_reactions([clic(position_case(1))])

    assert [(e.emoji, e.origine) for e in ecran._effets] == [
        (REACTIONS[1], Origine.MOI)
    ]


def test_la_reaction_de_l_adversaire_cree_un_effet_adverse():
    banc = en_partie()
    ecran = ecran_de(banc)

    banc.session.reaction_adverse = {"reaction": REACTIONS[0]}
    ecran.mettre_a_jour(0.0)

    assert [(e.emoji, e.origine) for e in ecran._effets] == [
        (REACTIONS[0], Origine.ADVERSAIRE)
    ]
    assert banc.session.reaction_adverse is None  # consommée une seule fois


def test_plusieurs_effets_coexistent_puis_expirent():
    banc = en_partie()
    ecran = ecran_de(banc)

    ecran._traiter_reactions([clic(position_case(0))])
    ecran.mettre_a_jour(1.0)
    banc.session.reaction_adverse = {"reaction": REACTIONS[1]}
    ecran.mettre_a_jour(0.0)
    assert len(ecran._effets) == 2

    ecran.mettre_a_jour(DUREE_EFFET_S - 1.0)  # le premier a atteint sa durée
    assert [e.origine for e in ecran._effets] == [Origine.ADVERSAIRE]

    ecran.mettre_a_jour(1.0)
    assert len(ecran._effets) == 0


def test_la_police_d_emoji_vient_du_theme_et_pas_du_systeme(monkeypatch):
    def interdit(*_args, **_kwargs):
        raise AssertionError("la police ne doit pas être cherchée sur le système")

    monkeypatch.setattr(pygame.font, "match_font", interdit)
    ressources = RessourcesFactices()
    banc = en_partie()
    ecran = ecran_de(banc, ressources)
    ecran._traiter_reactions([clic(position_case(0))])
    ecran.mettre_a_jour(0.1)

    ecran.dessiner(pygame.Surface((LAYOUT.largeur, LAYOUT.hauteur)))

    assert {nom for nom, _ in ressources.polices_demandees} == {"emoji"}
    assert len(ressources.polices_demandees) == 1  # chargée une fois, puis en cache


def test_un_effet_est_dessine_sur_le_terrain_et_nulle_part_ailleurs():
    banc = en_partie()
    ecran = ecran_de(banc)
    ecran.mettre_a_jour(0.1)
    sans = pygame.Surface((LAYOUT.largeur, LAYOUT.hauteur))
    avec = sans.copy()
    ecran.dessiner(sans)

    ecran._traiter_reactions([clic(position_case(0))])
    ecran.mettre_a_jour(0.1)
    ecran.dessiner(avec)

    def zone(surface, rectangle):
        return pygame.image.tobytes(surface.subsurface(rectangle), "RGBA")

    assert zone(avec, LAYOUT.terrain) != zone(sans, LAYOUT.terrain)
    for autre in ("identite_haute", "energie", "cartes"):
        rectangle = getattr(LAYOUT, autre)
        assert zone(avec, rectangle) == zone(sans, rectangle), autre


def test_les_images_d_emoji_du_theme_passent_avant_la_police():
    ressources = RessourcesFactices(images=NOMS_IMAGES_REACTIONS.values())
    banc = en_partie()
    ecran = ecran_de(banc, ressources)
    ecran._traiter_reactions([clic(position_case(0))])
    ecran.mettre_a_jour(0.1)

    surface = pygame.Surface((LAYOUT.largeur, LAYOUT.hauteur))
    ecran.dessiner(surface)

    assert sorted(ressources.images_demandees) == sorted(NOMS_IMAGES_REACTIONS.values())
    assert ressources.polices_demandees == []  # aucune police chargée
    case = GeometrieReactions(LAYOUT.identite_basse.width).case(0)
    centre = logique(LAYOUT.identite_basse, case.center)
    assert (
        surface.get_at(centre)[0] > 230 > 30 > surface.get_at(centre)[1]
    )  # l'image, pas un libellé


def test_la_police_n_est_chargee_que_s_il_manque_une_image():
    ressources = RessourcesFactices(images=[NOMS_IMAGES_REACTIONS[REACTIONS[0]]])
    ecran = ecran_de(en_partie(), ressources)
    ecran.mettre_a_jour(0.1)

    ecran.dessiner(pygame.Surface((LAYOUT.largeur, LAYOUT.hauteur)))

    assert ressources.images_demandees == [NOMS_IMAGES_REACTIONS[REACTIONS[0]]]
    assert [nom for nom, _ in ressources.polices_demandees] == ["emoji"]
