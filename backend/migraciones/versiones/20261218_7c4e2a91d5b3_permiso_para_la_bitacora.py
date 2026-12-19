"""permiso para la bitácora

Revisión: 7c4e2a91d5b3
Anterior: 1a876c12ed50
Fecha: 2026-12-18 01:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "7c4e2a91d5b3"
down_revision: str | None = "1a876c12ed50"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


PERMISO = "bitacora.ver"


def upgrade() -> None:
    # La bitácora ya se graba desde el inicio: aquí solo nace el permiso para consultarla
    op.execute(
        "INSERT INTO permisos (id, codigo, descripcion) VALUES (gen_random_uuid(), "
        f"'{PERMISO}', 'Consultar la bitácora y revertir desde ella') "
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
