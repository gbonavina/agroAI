from datetime import date


def validate_season_dates(harvest_date:date | None, expected_harvest_date: date, planting_date: date) -> None:
    if expected_harvest_date < planting_date:
        raise ValueError("A previsao de colheita deve ser depois do plantio")
    
    if harvest_date is not None:
        if harvest_date < planting_date:
            raise ValueError("A data da colheita deve ser depois do plantio")
        if harvest_date > date.today():
            raise ValueError("Nao é possível registrar uma colheita no futuro")