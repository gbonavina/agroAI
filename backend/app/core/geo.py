from geoalchemy2.shape import from_shape, to_shape
from shapely.geometry import shape, mapping


def geojson_to_wkb(geojson: dict):
    return from_shape(shape(geojson), srid=4326)


def wkb_to_geojson(wkb) -> dict:
    return mapping(to_shape(wkb))