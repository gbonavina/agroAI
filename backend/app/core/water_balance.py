"""Balanço hídrico climatológico mensal de Thornthwaite e Mather (1955).

As listas têm 12 valores, de janeiro a dezembro.
"""

from calendar import monthrange
from math import acos, exp, pi, radians, sin, tan

# água que o solo guarda ao alcance das raízes (CAD): premissa, varia com o solo e a cultura
SOIL_STORAGE_MM = 100.0

_COMMON_YEAR = 2023


def _daylight_hours(lat: float, month: int) -> float:
    """Duração média do dia, tomada no dia 15 do mês."""
    day_of_year = sum(monthrange(_COMMON_YEAR, m)[1] for m in range(1, month)) + 15
    declination = 0.409 * sin(2 * pi * day_of_year / 365 - 1.39)
    return 24 / pi * acos(-tan(radians(lat)) * tan(declination))


def thornthwaite_pet(monthly_temp: list[float], lat: float) -> list[float]:
    """Evapotranspiração potencial (ETP) de cada mês, em mm, pela temperatura média."""
    temps = [max(t, 0.0) for t in monthly_temp]
    heat = sum((t / 5) ** 1.514 for t in temps)
    a = 6.75e-7 * heat**3 - 7.71e-5 * heat**2 + 1.792e-2 * heat + 0.49239
    pet = []
    for month, t in enumerate(temps, start=1):
        # mês de 30 dias com 12 horas de luz; acima de 26,5 °C vale a equação de Willmott
        standard = 16 * (10 * t / heat) ** a if t < 26.5 else -415.85 + 32.24 * t - 0.43 * t**2
        days = monthrange(_COMMON_YEAR, month)[1]
        pet.append(standard * _daylight_hours(lat, month) / 12 * days / 30)
    return pet


def water_deficit(
    rain: list[float], pet: list[float], capacity: float = SOIL_STORAGE_MM
) -> list[float]:
    """Déficit hídrico de cada mês, em mm: a ETP que nem a chuva nem o solo atenderam."""
    storage = capacity
    deficit: list[float] = []
    # o ano se repete até a água no solo em janeiro bater com a do fim de dezembro
    for _ in range(100):
        start = storage
        deficit = []
        for p, e in zip(rain, pet, strict=True):
            if p >= e:
                storage = min(capacity, storage + p - e)
                deficit.append(0.0)
            else:
                # quanto mais seco o solo, menos água ele cede
                left = storage * exp((p - e) / capacity)
                deficit.append(e - p - (storage - left))
                storage = left
        if abs(storage - start) < 0.01:
            break
    return deficit
