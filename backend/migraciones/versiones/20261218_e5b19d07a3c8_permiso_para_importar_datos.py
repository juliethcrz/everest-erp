"""permiso para importar datos

Revisión: e5b19d07a3c8
Anterior: 7c4e2a91d5b3
Fecha: 2026-12-18 01:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "e5b19d07a3c8"
down_revision: str | None = "7c4e2a91d5b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


PERMISO = "datos.importar"


def upgrade() -> None:
    # Importar crea productos, clientas y ventas en bloque: es un permiso aparte
    op.execute(
        "INSERT INTO permisos (id, codigo, descripcion) VALUES (gen_random_uuid(), "
        f"'{PERMISO}', 'Importar productos, clientes y ventas desde Excel') "
        "ON CONFLICT (codigo) DO NOTHING"
    )
    op.execute(
        "INSERT INTO roles_permisos (rol_id, permiso_id) "
        "SELECT r.id, p.id FROM roles r, permisos p "
        f"WHERE r.nombre = 'Administrador' AND p.codigo = '{PERMISO}' ON CONFLICT DO NOTHING"
    )


def downgrade() -> None:
    op.execute(
        f"DELETE FROM roles_permisos WHERE permiso_id IN "
        f"(SELECT id FROM permisos WHERE codigo = '{PERMISO}')"
    )
    op.execute(f"DELETE FROM permisos WHERE codigo = '{PERMISO}'")
