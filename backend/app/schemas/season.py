from datetime import datetime, date

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enum import Crop
from app.core.season import validate_season_dates

class SeasonCreate(BaseModel):
    crop: Crop
    planting_date: date
    expected_harvest_date: date
    harvest_date: date | None = None

    @model_validator(mode="after")
    def check_dates(self):
        validate_season_dates(self.harvest_date, self.expected_harvest_date, self.planting_date)
        return self
    

class SeasonRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    field_id: int
    crop: Crop
    planting_date: date
    expected_harvest_date: date
    harvest_date: date | None = None
    created_at: datetime
    updated_at: datetime

class SeasonUpdate(BaseModel):
    crop: Crop | None = None
    planting_date: date | None = None
    expected_harvest_date: date | None = None
    harvest_date: date | None = None

class SeasonPage(BaseModel):
    items: list[SeasonRead]
    total: int
    limit: int
    offset: int
