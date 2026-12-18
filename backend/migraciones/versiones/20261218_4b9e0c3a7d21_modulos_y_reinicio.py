"""módulos activables (RF-004) y reinicio del sistema con respaldo (RF-068)

Revisión: 4b9e0c3a7d21
Anterior: 8c2d5e7f1a90
Fecha: 2026-12-18 22:47:57.044261
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "4b9e0c3a7d21"
down_revision: str | None = "8c2d5e7f1a90"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


PERMISOS = {
    "modulos.gestionar": "Activar y desactivar módulos del sistema",
    "sistema.reiniciar": "Reiniciar el sistema y descargar sus respaldos",
}
MODULOS = ("CARTERA", "ANALITICA", "PLANEACION", "DOCUMENTOS", "INTELIGENCIA")
CHECK = "ck_adjuntos_entidad_adjunto"


def _check_entidades(*entidades: str) -> None:
    op.drop_constraint(op.f(CHECK), "adjuntos", type_="check")
    lista = ", ".join(f"'{e}'" for e in entidades)
    op.create_check_constraint("entidad_adjunto", "adjuntos", f"entidad IN ({lista})")


def upgrade() -> None:
    op.create_table(
        "modulos",
        sa.Column("codigo", sa.String(length=30), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False),
        sa.Column(
            "actualizado_en",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("actualizado_por", sa.Uuid(), nullable=True),
        sa.PrimaryKeyConstraint("codigo", name=op.f("pk_modulos")),
    )
    # Una instalación arranca con todos los módulos encendidos
    valores = ", ".join(f"('{m}', true)" for m in MODULOS)
    op.execute(f"INSERT INTO modulos (codigo, activo) VALUES {valores}")

    # Los respaldos del reinicio se guardan como adjuntos de la empresa
    _check_entidades("COMPRA", "GASTO", "EMPRESA", "RESPALDO")

    for codigo, descripcion in PERMISOS.items():
        op.execute(
            "INSERT INTO permisos (id, codigo, descripcion) VALUES (gen_random_uuid(), "
            f"'{codigo}', '{descripcion}') ON CONFLICT (codigo) DO NOTHING"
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
    op.execute("DELETE FROM adjuntos WHERE entidad = 'RESPALDO'")
    _check_entidades("COMPRA", "GASTO", "EMPRESA")
    op.drop_table("modulos")
