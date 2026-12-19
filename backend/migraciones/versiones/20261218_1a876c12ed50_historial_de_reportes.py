"""historial de reportes

Revisión: 1a876c12ed50
Anterior: b365e58aa201
Fecha: 2026-12-18 00:31:36.434421
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "1a876c12ed50"
down_revision: str | None = "b365e58aa201"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PERMISO = "reportes.generar"


def upgrade() -> None:
    op.create_table(
        "reportes_generados",
        sa.Column("informe", sa.String(length=40), nullable=False),
        sa.Column("periodo", sa.String(length=7), nullable=False),
        sa.Column("formato", sa.String(length=10), nullable=False),
        sa.Column("archivos", sa.Integer(), nullable=False),
        sa.Column("detalle", sa.String(length=500), nullable=True),
        sa.Column("generado_por", sa.Uuid(), nullable=True),
        sa.Column("generado_por_correo", sa.String(length=120), nullable=False),
        sa.Column(
            "generado_en",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("enviado_a", sa.String(length=150), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reportes_generados")),
    )
    op.create_index(
        op.f("ix_reportes_generados_generado_en"),
        "reportes_generados",
        ["generado_en"],
        unique=False,
    )
    op.create_index(
        op.f("ix_reportes_generados_informe"), "reportes_generados", ["informe"], unique=False
    )
    # El historial solo crece: PostgreSQL rechaza cualquier cambio o borrado, venga de donde
    # venga, para que nadie pueda tapar que sacó un informe con costos
    op.execute(
        """
        CREATE FUNCTION reportes_generados_solo_agregar() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'El historial de reportes no se puede modificar ni borrar';
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        "CREATE TRIGGER reportes_generados_inmutable BEFORE UPDATE OR DELETE "
        "ON reportes_generados FOR EACH ROW EXECUTE FUNCTION reportes_generados_solo_agregar()"
    )
    op.execute(
        "INSERT INTO permisos (id, codigo, descripcion) VALUES (gen_random_uuid(), "
        f"'{PERMISO}', 'Generar y descargar los informes del mes') ON CONFLICT (codigo) DO NOTHING"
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
    op.execute("DROP TRIGGER reportes_generados_inmutable ON reportes_generados")
    op.execute("DROP FUNCTION reportes_generados_solo_agregar()")
    op.drop_index(op.f("ix_reportes_generados_informe"), table_name="reportes_generados")
    op.drop_index(op.f("ix_reportes_generados_generado_en"), table_name="reportes_generados")
    op.drop_table("reportes_generados")
