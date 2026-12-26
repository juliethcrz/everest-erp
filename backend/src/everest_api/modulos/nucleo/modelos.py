import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Table,
    func,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from everest_api.core.modelo_base import Base, ConAutor, ConBorradoLogico, ConFechas, ConId


class Empresa(ConId, ConFechas, Base):
    """Datos del negocio que usa la instalación. Tiene una sola fila (ADR 001)."""

    __tablename__ = "empresa"

    nombre: Mapped[str] = mapped_column(String(150))
    nit: Mapped[str | None] = mapped_column(String(20))
    direccion: Mapped[str | None] = mapped_column(String(200))
    ciudad: Mapped[str | None] = mapped_column(String(80))
    telefono: Mapped[str | None] = mapped_column(String(30))
    correo: Mapped[str | None] = mapped_column(String(120))
    # A quien se envía el paquete contable de cada mes desde Reportes
    correo_contador: Mapped[str | None] = mapped_column(String(120))
    moneda: Mapped[str] = mapped_column(String(3), default="COP")
    zona_horaria: Mapped[str] = mapped_column(String(40), default="America/Bogota")

    # Parámetros del negocio (RF-002): los usa el tablero y se cambian desde Configuración
    meta_ventas_mensual: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal(7_000_000), server_default="7000000"
    )
    margen_objetivo_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal(40), server_default="40"
    )
    ticket_objetivo: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    descuento_maximo_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal(20), server_default="20"
    )


class Sede(ConId, ConFechas, ConBorradoLogico, Base):
    __tablename__ = "sedes"

    nombre: Mapped[str] = mapped_column(String(80), unique=True)
    ciudad: Mapped[str] = mapped_column(String(80))
    direccion: Mapped[str | None] = mapped_column(String(200))


roles_permisos = Table(
    "roles_permisos",
    Base.metadata,
    Column("rol_id", ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
    Column("permiso_id", ForeignKey("permisos.id", ondelete="CASCADE"), primary_key=True),
)

usuarios_roles = Table(
    "usuarios_roles",
    Base.metadata,
    Column("usuario_id", ForeignKey("usuarios.id", ondelete="CASCADE"), primary_key=True),
    Column("rol_id", ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
)


class Permiso(ConId, Base):
    """Una acción concreta sobre un recurso, por ejemplo `ventas.anular`."""

    __tablename__ = "permisos"

    codigo: Mapped[str] = mapped_column(String(60), unique=True)
    descripcion: Mapped[str] = mapped_column(String(200))


class Rol(ConId, ConFechas, Base):
    __tablename__ = "roles"

    nombre: Mapped[str] = mapped_column(String(60), unique=True)
    descripcion: Mapped[str | None] = mapped_column(String(200))
    es_del_sistema: Mapped[bool] = mapped_column(default=False)

    permisos: Mapped[list[Permiso]] = relationship(secondary=roles_permisos)


class Usuario(ConId, ConFechas, ConAutor, ConBorradoLogico, Base):
    __tablename__ = "usuarios"

    correo: Mapped[str] = mapped_column(String(120), unique=True)
    hash_contrasena: Mapped[str] = mapped_column(String(255))
    nombre: Mapped[str] = mapped_column(String(120))
    sede_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sedes.id"))
    # Cambiarlo invalida de inmediato todos los tokens emitidos (ADR 007)
    version_token: Mapped[int] = mapped_column(default=1)
    # La contraseña que asigna el administrador es temporal: se cambia en el primer ingreso
    debe_cambiar_contrasena: Mapped[bool] = mapped_column(default=False, server_default="false")
    intentos_fallidos: Mapped[int] = mapped_column(default=0)
    bloqueado_hasta: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ultimo_acceso: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    roles: Mapped[list[Rol]] = relationship(secondary=usuarios_roles)


class TokenRecuperacion(ConId, Base):
    """Enlace para restablecer la contraseña (RF-007). Se guarda solo su huella SHA-256:
    quien lea la base no puede usar los enlaces."""

    __tablename__ = "tokens_recuperacion"

    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), index=True
    )
    hash_token: Mapped[str] = mapped_column(String(64), unique=True)
    expira_en: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    usado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ip: Mapped[str | None] = mapped_column(String(45))
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TokenRefresco(ConId, Base):
    """Se guarda solo el hash: si alguien lee la tabla, no puede usar los tokens."""

    __tablename__ = "tokens_refresco"

    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), index=True
    )
    hash_token: Mapped[str] = mapped_column(String(64), unique=True)
    expira_en: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revocado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reemplazado_por: Mapped[uuid.UUID | None]
    # «Recordarme»: la cookie sobrevive al cierre del navegador. Pasa a cada token que rota
    recordar: Mapped[bool] = mapped_column(default=True, server_default=true())
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Secuencia(ConId, Base):
    """Consecutivos sin huecos para documentos: VTA-000042, CMP-000007."""

    __tablename__ = "secuencias"

    codigo: Mapped[str] = mapped_column(String(20), unique=True)
    prefijo: Mapped[str] = mapped_column(String(10))
    siguiente: Mapped[int] = mapped_column(default=1)


class RegistroAuditoria(Base):
    """Solo crece: en la base un trigger rechaza modificarla, borrarla o vaciarla."""

    __tablename__ = "auditoria"
    # Para contar rápido los intentos fallidos de una dirección en los últimos minutos
    __table_args__ = (Index("ix_auditoria_ip_creado_en", "ip", "creado_en"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    entidad: Mapped[str] = mapped_column(String(60))
    entidad_id: Mapped[str] = mapped_column(String(40))
    accion: Mapped[str] = mapped_column(String(30))
    antes: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    despues: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    usuario_id: Mapped[uuid.UUID | None]
    # Se copia el correo para que el registro sobreviva aunque el usuario se desactive
    usuario_correo: Mapped[str | None] = mapped_column(String(120))
    ip: Mapped[str | None] = mapped_column(String(45))
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
