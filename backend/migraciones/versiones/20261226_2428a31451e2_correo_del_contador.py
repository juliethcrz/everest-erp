"""correo del contador

Revisión: 2428a31451e2
Anterior: d4795c4f5fec
Fecha: 2026-12-26 03:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "2428a31451e2"
down_revision: str | None = "d4795c4f5fec"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # A quien se envía el paquete contable desde Reportes
    op.add_column("empresa", sa.Column("correo_contador", sa.String(length=120), nullable=True))


def downgrade() -> None:
    op.drop_column("empresa", "correo_contador")
