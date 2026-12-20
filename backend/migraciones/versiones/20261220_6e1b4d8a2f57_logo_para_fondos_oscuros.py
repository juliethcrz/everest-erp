"""logo para fondos oscuros

Revisión: 6e1b4d8a2f57
Anterior: 2c7a9e5d1f36
Fecha: 2026-12-20 20:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "6e1b4d8a2f57"
down_revision: str | None = "2c7a9e5d1f36"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CHECK = "ck_adjuntos_entidad_adjunto"


def _entidades(*entidades: str) -> None:
    op.drop_constraint(op.f(CHECK), "adjuntos", type_="check")
    lista = ", ".join(f"'{e}'" for e in entidades)
    op.create_check_constraint("entidad_adjunto", "adjuntos", f"entidad IN ({lista})")


def upgrade() -> None:
    # La versión del logo que se ve sobre el menú azul y en el modo oscuro
    _entidades("COMPRA", "GASTO", "EMPRESA", "LOGO_OSCURO", "RESPALDO")


def downgrade() -> None:
    op.execute("DELETE FROM adjuntos WHERE entidad = 'LOGO_OSCURO'")
    _entidades("COMPRA", "GASTO", "EMPRESA", "RESPALDO")
