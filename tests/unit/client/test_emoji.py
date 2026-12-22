"""Rendu des emoji : repli ASCII quand la police ne sait pas dessiner, et cache."""

import pygame
import pytest

from aiematour.client.rendering.emoji import (
    LIBELLES_REACTIONS,
    NOMS_IMAGES_REACTIONS,
    RenduEmoji,
    rendre_reaction,
)
from aiematour.common.reactions import REACTIONS


@pytest.fixture(scope="module", autouse=True)
def _pygame():
    pygame.font.init()
    yield


class PoliceFactice:
    """Police dont on choisit les caractères qu'elle sait dessiner.

    Comme une vraie police, elle rend le même petit carré pour tout caractère
    qu'elle ne possède pas.
    """

    def __init__(self, sait: set[str]):
        self.sait = sait
        self.rendus: list[str] = []

    def render(self, texte, antialias, couleur):
        self.rendus.append(texte)
        if texte in self.sait:
            surface = pygame.Surface((30, 40), pygame.SRCALPHA)
            surface.fill((*couleur, 255))
        else:
            surface = pygame.Surface((12, 20), pygame.SRCALPHA)
            surface.fill((*couleur, 128))
        return surface


@pytest.fixture
def repli():
    return pygame.font.Font(None, 20)


def test_une_police_sans_emoji_donne_le_libelle_ascii(repli):
    police = PoliceFactice(set())

    for reaction in REACTIONS:
        assert rendre_reaction(reaction, police, repli).get_size() == (
            repli.render(LIBELLES_REACTIONS[reaction], True, (255, 255, 255)).get_size()
        )


def test_une_police_qui_sait_dessiner_l_emoji_est_utilisee(repli):
    police = PoliceFactice(set(REACTIONS))

    rendu = rendre_reaction(REACTIONS[0], police, repli)

    assert rendu.get_size() == (30, 40)


def test_l_emoji_est_rendu_une_fois_puis_servi_depuis_le_cache(repli):
    police = PoliceFactice(set(REACTIONS))
    rendu = RenduEmoji(police, repli)

    premiere = rendu.surface(REACTIONS[0])
    deuxieme = rendu.surface(REACTIONS[0])

    assert premiere is deuxieme
    rendus_apres_le_premier = len(police.rendus)
    rendu.surface(REACTIONS[0])
    assert len(police.rendus) == rendus_apres_le_premier  # plus aucun rendu


def test_un_emoji_est_reduit_a_la_hauteur_demandee_en_gardant_ses_proportions(repli):
    rendu = RenduEmoji(PoliceFactice(set(REACTIONS)), repli)

    assert rendu.surface(REACTIONS[0], 20).get_size() == (15, 20)
    assert rendu.surface(REACTIONS[0]).get_size() == (30, 40)  # taille d'origine


def test_la_police_par_defaut_de_pygame_n_a_pas_d_emoji_et_donne_le_libelle(repli):
    # Régression : ``Font.metrics`` répond aussi pour un glyphe manquant, ce qui
    # affichait le petit carré au lieu du libellé de repli.
    police = pygame.font.Font(None, 30)

    for reaction in REACTIONS:
        attendu = repli.render(LIBELLES_REACTIONS[reaction], True, (255, 255, 255))
        assert pygame.image.tobytes(
            rendre_reaction(reaction, police, repli), "RGBA"
        ) == pygame.image.tobytes(attendu, "RGBA")


def test_un_libelle_de_repli_n_est_pas_redimensionne(repli):
    police = PoliceFactice(set())
    rendu = RenduEmoji(police, repli)

    assert rendu.surface(REACTIONS[0], 10).get_size() == (
        rendu.surface(REACTIONS[0]).get_size()
    )


class PoliceSansCaractereAbsent(PoliceFactice):
    """Police dont le caractère manquant est vide : Pygame refuse de le rendre."""

    def render(self, texte, antialias, couleur):
        if texte not in self.sait:
            raise pygame.error("Text has zero width")
        return super().render(texte, antialias, couleur)


def test_un_caractere_absent_vide_n_empeche_pas_d_afficher_l_emoji(repli):
    # Régression : l'exception du rendu du caractère manquant faisait croire que
    # l'emoji était absent, d'où des libellés avec une police d'emoji valide.
    police = PoliceSansCaractereAbsent(set(REACTIONS))

    assert RenduEmoji(police, repli).surface(REACTIONS[0]).get_size() == (30, 40)


def test_un_emoji_que_la_police_ne_peut_pas_rendre_donne_le_libelle(repli):
    police = PoliceSansCaractereAbsent(set())

    rendu = RenduEmoji(police, repli).surface(REACTIONS[0])

    assert (
        rendu.get_size()
        == repli.render(
            LIBELLES_REACTIONS[REACTIONS[0]], True, (255, 255, 255)
        ).get_size()
    )


def test_le_libelle_de_repli_est_signale_dans_les_logs(repli, caplog):
    RenduEmoji(PoliceFactice(set()), repli).surface(REACTIONS[0])

    assert "libellé ASCII" in caplog.text


# -- Images d'emoji du thème ------------------------------------------------------


def image(couleur, taille=(128, 128)):
    surface = pygame.Surface(taille, pygame.SRCALPHA)
    surface.fill(couleur)
    return surface


def test_les_images_et_les_libelles_couvrent_les_memes_emoji():
    assert tuple(NOMS_IMAGES_REACTIONS) == REACTIONS == tuple(LIBELLES_REACTIONS)
    assert all(nom.startswith("emoji_") for nom in NOMS_IMAGES_REACTIONS.values())


def test_l_image_du_theme_passe_avant_la_police_et_le_libelle(repli):
    police = PoliceFactice(set(REACTIONS))
    rendu = RenduEmoji(police, repli, images={REACTIONS[0]: image((255, 0, 0, 255))})

    surface = rendu.surface(REACTIONS[0], 22)

    assert surface.get_size() == (22, 22)
    assert surface.get_at((11, 11))[0] > 240 and surface.get_at((11, 11))[1] < 15
    assert police.rendus == []  # la police n'a pas été sollicitée


def test_sans_police_une_image_suffit_et_un_emoji_sans_image_a_son_libelle(repli):
    rendu = RenduEmoji(None, repli, images={REACTIONS[0]: image((0, 255, 0, 255))})

    assert rendu.surface(REACTIONS[0], 40).get_size() == (40, 40)
    assert (
        rendu.surface(REACTIONS[1]).get_size()
        == repli.render(
            LIBELLES_REACTIONS[REACTIONS[1]], True, (255, 255, 255)
        ).get_size()
    )


def test_une_image_est_reduite_en_gardant_ses_proportions_et_mise_en_cache(repli):
    rendu = RenduEmoji(
        None, repli, images={REACTIONS[0]: image((0, 0, 255, 255), (136, 128))}
    )

    reduite = rendu.surface(REACTIONS[0], 64)

    assert reduite.get_size() == (68, 64)
    assert rendu.surface(REACTIONS[0], 64) is reduite
