from typing import Literal
from pydantic import BaseModel, model_validator

from shapely.geometry import shape

class GeoJSONPolygon(BaseModel):
    type: Literal["Polygon"]
    coordinates: list[list[tuple[float, float]]]

    @model_validator(mode="after")
    def check_polygon(self):
        if not self.coordinates:
            raise ValueError("O poligono precisa ter pelo menos um anel")
        
        for ring in self.coordinates:
            if (len(ring) < 4):
                raise ValueError("Cada anel do poligono tem que ter pelo menos 4 pontos")
            
            if (ring[0] != ring[-1]):
                raise ValueError("O poligono precisa fechar")

            for lon, lat in ring:
                if not (-180 <= lon <= 180) or not (-90 <= lat <= 90):
                    raise ValueError("Latitude ou longitude invalida")

        if not shape(self.model_dump()).is_valid:
            raise ValueError("O poligono e invalido")

        return self