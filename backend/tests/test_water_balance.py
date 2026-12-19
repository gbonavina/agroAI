"""Balanço hídrico de Thornthwaite-Mather, conferido com contas feitas à mão."""

import pytest

from app.core.water_balance import thornthwaite_pet, water_deficit


def test_no_deficit_when_it_rains_enough() -> None:
    assert water_deficit([150.0] * 12, [100.0] * 12) == [0] * 12


def test_soil_water_reduces_the_deficit() -> None:
    """Um mês sem chuva: o solo cheio cede 100 x (1 - 1/e) = 63,2 dos 100 mm."""
    rain = [200.0] * 12
    rain[6] = 0.0

    deficit = water_deficit(rain, [100.0] * 12)

    assert deficit[6] == pytest.approx(36.79, abs=0.01)
    assert sum(deficit) == deficit[6]


def test_larger_soil_storage_means_less_deficit() -> None:
    rain, pet = [200.0] * 6 + [20.0] * 6, [100.0] * 12

    assert sum(water_deficit(rain, pet, 150)) < sum(water_deficit(rain, pet, 50))


def test_dry_climate_does_not_start_with_a_full_soil() -> None:
    """Sem chuva nenhuma, o solo não tem o que ceder: o déficit é toda a ETP."""
    assert sum(water_deficit([0.0] * 12, [100.0] * 12)) == pytest.approx(1200, abs=0.1)


def test_pet_at_the_equator() -> None:
    """Com 20 °C o ano todo: I = 97,87, a = 2,14, ETP = 16 x (200 / I)^a = 73,8 por 30 dias."""
    pet = thornthwaite_pet([20.0] * 12, lat=0)

    assert pet[3] == pytest.approx(73.8, abs=0.3)
    assert pet[0] == pytest.approx(pet[3] * 31 / 30)


def test_pet_follows_day_length_in_the_southern_hemisphere() -> None:
    pet = thornthwaite_pet([22.0] * 12, lat=-23)

    assert pet[11] > pet[5] * 1.2
