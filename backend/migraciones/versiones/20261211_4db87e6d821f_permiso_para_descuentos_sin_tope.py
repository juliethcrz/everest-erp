"""permiso para descuentos sin tope

Revisión: 4db87e6d821f
Anterior: c3c0156e057d
Fecha: 2026-12-11 20:55:58.671873
"""

from collections.abc import Sequence

from alembic import op

revision: str = "4db87e6d821f"
down_revision: str | None = "c3c0156e057d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


PERMISO = "ventas.descuento_sin_tope"


def upgrade() -> None:
    # Los permisos viven en datos, no en el esquema: la migración los crea en toda base
    # existente y se los da al Administrador, que conserva el acceso completo
    op.execute(
        "INSERT INTO permisos (id, codigo, descripcion) VALUES "
        f"(gen_random_uuid(), '{PERMISO}', 'Dar descuentos por encima del tope permitido') "
        "ON CONFLICT (codigo) DO NOTHING"
    )
    op.execute(
        "INSERT INTO roles_permisos (rol_id, permiso_id) "
        "SELECT r.id, p.id FROM roles r, permisos p "
        f"WHERE r.nombre = 'Administrador' AND p.codigo = '{PERMISO}' "
        "ON CONFLICT DO NOTHING"
    )


def downgrade() -> None:
    op.execute(
        f"DELETE FROM roles_permisos WHERE permiso_id IN "
        f"(SELECT id FROM permisos WHERE codigo = '{PERMISO}')"
    )
    op.execute(f"DELETE FROM permisos WHERE codigo = '{PERMISO}'")
