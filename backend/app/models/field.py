from geoalchemy2 import Geography, Geometry, WKBElement

from sqlalchemy import ForeignKey, String, func, DateTime, cast
from sqlalchemy.orm import Mapped, mapped_column, column_property

from app.models.base import Base
from datetime import datetime


class Field(Base):
    __tablename__ = "fields"

    id: Mapped[int] = mapped_column(primary_key=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    geom: Mapped[WKBElement] = mapped_column(Geometry(geometry_type="POLYGON", srid=4326))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    area_ha: Mapped[float] = column_property(
        func.ST_Area(cast(geom, Geography)) / 10000
    )