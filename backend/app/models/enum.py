import enum

class Crop(str, enum.Enum):
    SOJA = "soja"
    MILHO = "milho"
    CAFE = "cafe"
    CANA = "cana"
    LARANJA = "laranja"