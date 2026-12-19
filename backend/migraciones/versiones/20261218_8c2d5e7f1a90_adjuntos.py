"""adjuntos de compras, gastos y el logo (RF-056, RF-003)

Revisión: 8c2d5e7f1a90
Anterior: 3f8a61d2c4b7
Fecha: 2026-12-18 22:09:41.896229
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "8c2d5e7f1a90"
down_revision: str | None = "3f8a61d2c4b7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "adjuntos",
        sa.Column(
            "entidad",
            sa.Enum(
                "COMPRA",
                "GASTO",
                "EMPRESA",
                name="entidad_adjunto",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("entidad_id", sa.Uuid(), nullable=False),
        sa.Column("nombre", sa.String(length=150), nullable=False),
        sa.Column("tipo", sa.String(length=40), nullable=False),
        sa.Column("tamano", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("clave", sa.String(length=200), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "actualizado_en",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("creado_por", sa.Uuid(), nullable=True),
        sa.Column("activo", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_adjuntos")),
        sa.UniqueConstraint("clave", name=op.f("uq_adjuntos_clave")),
    )
    op.create_index("ix_adjuntos_entidad", "adjuntos", ["entidad", "entidad_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_adjuntos_entidad", table_name="adjuntos")
    op.drop_table("adjuntos")
