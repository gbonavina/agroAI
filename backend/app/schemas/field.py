from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, AliasChoices
from geoalchemy2.elements import WKBElement

from app.schemas.geo import GeoJSONPolygon
from app.core.geo import wkb_to_geojson

# Remove os espaços das pontas antes de validar o tamanho: "   " conta como vazio.
FarmText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]

class FieldCreate(BaseModel):
    name: FarmText
    geometry: GeoJSONPolygon

class FieldUpdate(BaseModel):
    name: FarmText | None = Field(default=None)
    geometry: GeoJSONPolygon | None = Field(default=None)

class FieldRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    farm_id: int
    name: str
    geometry: GeoJSONPolygon = Field(validation_alias=AliasChoices("geom", "geometry"))
    created_at: datetime
    updated_at: datetime
    area_ha: float

    @field_validator("geometry", mode="before")
    @classmethod
    def convert_geom(cls, value):
        if isinstance(value, WKBElement):
            return wkb_to_geojson(value)
        return value

class FieldPage(BaseModel):
    items: list[FieldRead]
    total: int
    limit: int
    offset: int
