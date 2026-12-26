"""impulsores con evidencia y precisión de las proyecciones

Revisión: d4795c4f5fec
Anterior: 6e1b4d8a2f57
Fecha: 2026-12-26 02:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d4795c4f5fec"
down_revision: str | None = "6e1b4d8a2f57"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Los escenarios dejan de ser porcentajes fijos: salen del error del modelo
    op.create_table(
        "ajustes_impulsor",
        sa.Column(
            "impulsor",
            sa.Enum(
                "CLIENTES",
                "FRECUENCIA",
                "TICKET",
                "MARGEN",
                "TENDENCIA",
                name="clave_impulsor",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("valor", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("justificacion", sa.String(length=300), nullable=False),
        sa.Column("creado_por", sa.String(length=120), nullable=False),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("retirado_por", sa.String(length=120), nullable=True),
        sa.Column("retirado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ajustes_impulsor")),
    )
    op.create_index(
        "ix_ajustes_impulsor_vigente",
        "ajustes_impulsor",
        ["impulsor"],
        unique=True,
        postgresql_where=sa.text("retirado_en IS NULL"),
    )
    op.create_table(
        "proyecciones_registradas",
        sa.Column("mes", sa.Date(), nullable=False),
        sa.Column("ventas", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("conservador", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("optimista", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("con_ajustes", sa.Boolean(), nullable=False),
        sa.Column(
            "registrada_en",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_proyecciones_registradas")),
        sa.UniqueConstraint("mes", name=op.f("uq_proyecciones_registradas_mes")),
    )
    op.drop_column("supuestos_proyeccion", "crecimiento_base_pct")
    op.drop_column("supuestos_proyeccion", "crecimiento_conservador_pct")
    op.drop_column("supuestos_proyeccion", "crecimiento_optimista_pct")


def downgrade() -> None:
    op.add_column(
        "supuestos_proyeccion",
        sa.Column(
            "crecimiento_optimista_pct",
            sa.NUMERIC(precision=5, scale=2),
            server_default=sa.text("'3'::numeric"),
            autoincrement=False,
            nullable=False,
        ),
    )
    op.add_column(
        "supuestos_proyeccion",
        sa.Column(
            "crecimiento_conservador_pct",
            sa.NUMERIC(precision=5, scale=2),
            server_default=sa.text("'0'::numeric"),
            autoincrement=False,
            nullable=False,
        ),
    )
    op.add_column(
        "supuestos_proyeccion",
        sa.Column(
            "crecimiento_base_pct",
            sa.NUMERIC(precision=5, scale=2),
            server_default=sa.text("1.5"),
            autoincrement=False,
            nullable=False,
        ),
    )
    op.drop_table("proyecciones_registradas")
    op.drop_index(
        "ix_ajustes_impulsor_vigente",
        table_name="ajustes_impulsor",
        postgresql_where=sa.text("retirado_en IS NULL"),
    )
    op.drop_table("ajustes_impulsor")
