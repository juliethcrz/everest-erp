"""permiso para estadísticas

Revisión: b7e3d41a9c52
Anterior: 6cb6b068d4fa
Fecha: 2026-12-15 18:10:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "b7e3d41a9c52"
down_revision: str | None = "6cb6b068d4fa"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


PERMISO = "estadisticas.ver"


def upgrade() -> None:
    # Los permisos viven en datos, no en el esquema: la migración lo crea en toda base
    # existente y se lo da al Administrador, que conserva el acceso completo
    op.execute(
        "INSERT INTO permisos (id, codigo, descripcion) VALUES "
        f"(gen_random_uuid(), '{PERMISO}', 'Ver las estadísticas del negocio') "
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
