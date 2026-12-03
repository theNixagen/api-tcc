from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class Evento(Base):
    __tablename__ = "eventos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tipo_evento: Mapped[str] = mapped_column(String(10), nullable=False)
    data_hora: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("NOW()")
    )
    placa: Mapped[str] = mapped_column(String(10), nullable=False)
    portaria_id: Mapped[int | None] = mapped_column(ForeignKey("portarias.id"))
    leitura_id: Mapped[int | None] = mapped_column(ForeignKey("leituras.id"))
