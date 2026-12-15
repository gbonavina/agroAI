from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import ForeignKey, Date, Enum, func, DateTime

from datetime import date, datetime

from app.models.base import Base
from app.models.enum import Crop

class Season(Base):
    __tablename__ = "seasons"

    id: Mapped[int] = mapped_column(primary_key=True)
    field_id: Mapped[int] = mapped_column(ForeignKey("fields.id", ondelete="CASCADE"), index=True)

    crop: Mapped[Crop] = mapped_column(Enum(Crop, native_enum=False, length=20, values_callable=lambda e: [m.value for m in e], create_constraint=True, name="crop"))
    planting_date: Mapped[date] = mapped_column(Date())
    expected_harvest_date: Mapped[date] = mapped_column(Date())
    harvest_date: Mapped[date | None] = mapped_column(Date())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())