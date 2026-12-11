"""segmento de clientes calculado con RFM

Revisión: c3c0156e057d
Anterior: 11ae400769d8
Fecha: 2026-12-11 20:39:27.505184
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c3c0156e057d"
down_revision: str | None = "11ae400769d8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # PostgreSQL elimina junto con la columna el CHECK que validaba sus valores
    op.drop_column("terceros", "segmento")


def downgrade() -> None:
    op.add_column(
        "terceros",
        sa.Column("segmento", sa.String(30), server_default="NUEVO", nullable=False),
    )
    op.create_check_constraint(
        op.f("ck_terceros_segmento"),
        "terceros",
        "segmento IN ('NUEVO', 'REGULAR', 'FRECUENTE', 'VIP', 'EN_RIESGO')",
    )
