"""supuestos de proyección y permisos de inteligencia

Revisión: 2205af24397c
Anterior: b7e3d41a9c52
Fecha: 2026-12-16 22:07:05.804549
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "2205af24397c"
down_revision: str | None = "b7e3d41a9c52"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PERMISOS = {
    "proyecciones.ver": "Ver proyecciones y cambiar sus supuestos",
    "inteligencia.simular": "Usar los simuladores y recomendaciones",
}


def upgrade() -> None:
    op.create_table(
        "supuestos_proyeccion",
        sa.Column(
            "crecimiento_conservador_pct",
            sa.Numeric(precision=5, scale=2),
            server_default="0",
            nullable=False,
        ),
        sa.Column(
            "crecimiento_base_pct",
            sa.Numeric(precision=5, scale=2),
            server_default="1.5",
            nullable=False,
        ),
        sa.Column(
            "crecimiento_optimista_pct",
            sa.Numeric(precision=5, scale=2),
            server_default="3",
            nullable=False,
        ),
        sa.Column(
            "retiro_mensual", sa.Numeric(precision=14, scale=2), server_default="0", nullable=False
        ),
        sa.Column(
            "reinversion_mensual",
            sa.Numeric(precision=14, scale=2),
            server_default="0",
            nullable=False,
        ),
        sa.Column(
            "gastos_fijos_adicionales",
            sa.Numeric(precision=14, scale=2),
            server_default="0",
            nullable=False,
        ),
        sa.Column("caja_contada", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("caja_contada_el", sa.Date(), nullable=True),
        sa.Column("actualizado_por", sa.String(length=120), nullable=True),
        sa.Column(
            "actualizado_en",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_supuestos_proyeccion")),
    )
    # Los permisos viven en datos: se crean en toda base existente y se le dan al
    # Administrador, que conserva el acceso completo
    for codigo, descripcion in PERMISOS.items():
        op.execute(
            "INSERT INTO permisos (id, codigo, descripcion) VALUES "
            f"(gen_random_uuid(), '{codigo}', '{descripcion}') ON CONFLICT (codigo) DO NOTHING"
        )
        op.execute(
            "INSERT INTO roles_permisos (rol_id, permiso_id) "
            "SELECT r.id, p.id FROM roles r, permisos p "
            f"WHERE r.nombre = 'Administrador' AND p.codigo = '{codigo}' ON CONFLICT DO NOTHING"
        )


def downgrade() -> None:
    for codigo in PERMISOS:
        op.execute(
            "DELETE FROM roles_permisos WHERE permiso_id IN "
            f"(SELECT id FROM permisos WHERE codigo = '{codigo}')"
        )
        op.execute(f"DELETE FROM permisos WHERE codigo = '{codigo}'")
    op.drop_table("supuestos_proyeccion")
