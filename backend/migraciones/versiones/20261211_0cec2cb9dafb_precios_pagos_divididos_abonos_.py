"""precios pagos divididos abonos restaurables y parametros

Revisión: 0cec2cb9dafb
Anterior: 6b7681ac4d30
Fecha: 2026-12-11 22:42:02.891101
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0cec2cb9dafb"
down_revision: str | None = "6b7681ac4d30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PERMISOS = {
    "cartera.eliminar_abono": "Eliminar y restaurar abonos",
    "configuracion.gestionar": "Cambiar los datos y parámetros de la empresa",
}
MEDIO_SEGUN_FORMA = (
    "(forma_pago = 'CONTADO' AND (medio_pago IS NOT NULL OR saldo_aplicado = total)) "
    "OR (forma_pago = 'CREDITO' AND medio_pago IS NULL)"
)


def upgrade() -> None:
    op.create_table(
        "historial_precios",
        sa.Column("variante_id", sa.Uuid(), nullable=False),
        sa.Column("precio_anterior", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("precio_nuevo", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("responsable_id", sa.Uuid(), nullable=True),
        sa.Column("responsable_nombre", sa.String(length=120), nullable=False),
        sa.Column(
            "fecha", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["variante_id"],
            ["variantes.id"],
            name=op.f("fk_historial_precios_variante_id_variantes"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_historial_precios")),
    )
    op.create_index(
        "ix_historial_precios_variante", "historial_precios", ["variante_id", "fecha"], unique=False
    )
    op.create_table(
        "pagos_venta",
        sa.Column("venta_id", sa.Uuid(), nullable=False),
        sa.Column(
            "medio_pago",
            sa.Enum(
                "EFECTIVO",
                "NEQUI",
                "DAVIPLATA",
                "TRANSFERENCIA",
                "TARJETA",
                name="medio_pago",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("valor", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("valor > 0", name=op.f("ck_pagos_venta_valor_positivo")),
        sa.ForeignKeyConstraint(
            ["venta_id"],
            ["ventas.id"],
            name=op.f("fk_pagos_venta_venta_id_ventas"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pagos_venta")),
    )
    op.create_index(op.f("ix_pagos_venta_venta_id"), "pagos_venta", ["venta_id"], unique=False)
    op.add_column(
        "empresa",
        sa.Column(
            "meta_ventas_mensual",
            sa.Numeric(precision=14, scale=2),
            server_default="7000000",
            nullable=False,
        ),
    )
    op.add_column(
        "empresa",
        sa.Column(
            "margen_objetivo_pct",
            sa.Numeric(precision=5, scale=2),
            server_default="40",
            nullable=False,
        ),
    )
    op.add_column(
        "empresa", sa.Column("ticket_objetivo", sa.Numeric(precision=14, scale=2), nullable=True)
    )
    op.add_column(
        "empresa",
        sa.Column(
            "descuento_maximo_pct",
            sa.Numeric(precision=5, scale=2),
            server_default="20",
            nullable=False,
        ),
    )
    op.add_column(
        "recibos_pago", sa.Column("eliminado_en", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("recibos_pago", sa.Column("eliminado_por", sa.Uuid(), nullable=True))
    op.add_column(
        "recibos_pago", sa.Column("motivo_eliminacion", sa.String(length=300), nullable=True)
    )
    # Los pagos de contado pasan a su propia tabla, que admite dos medios en una venta
    op.execute(
        "INSERT INTO pagos_venta (id, venta_id, medio_pago, valor) "
        "SELECT gen_random_uuid(), id, medio_pago, total - saldo_aplicado FROM ventas "
        "WHERE medio_pago IS NOT NULL AND total > saldo_aplicado"
    )
    # El historial arranca con el precio vigente de cada variante
    op.execute(
        "INSERT INTO historial_precios (id, variante_id, precio_nuevo, responsable_nombre) "
        "SELECT gen_random_uuid(), id, precio_venta, 'Carga inicial' FROM variantes"
    )
    for codigo, descripcion in PERMISOS.items():
        op.execute(
            sa.text(
                "INSERT INTO permisos (id, codigo, descripcion) "
                "VALUES (gen_random_uuid(), :c, :d) ON CONFLICT (codigo) DO NOTHING"
            ).bindparams(c=codigo, d=descripcion)
        )
        op.execute(
            sa.text(
                "INSERT INTO roles_permisos (rol_id, permiso_id) "
                "SELECT r.id, p.id FROM roles r, permisos p "
                "WHERE r.nombre = 'Administrador' AND p.codigo = :c ON CONFLICT DO NOTHING"
            ).bindparams(c=codigo)
        )
    # PostgreSQL elimina junto con la columna el CHECK que la relacionaba con forma_pago
    op.drop_column("ventas", "medio_pago")


def downgrade() -> None:
    for codigo in PERMISOS:
        op.execute(
            sa.text(
                "DELETE FROM roles_permisos WHERE permiso_id IN "
                "(SELECT id FROM permisos WHERE codigo = :c)"
            ).bindparams(c=codigo)
        )
        op.execute(sa.text("DELETE FROM permisos WHERE codigo = :c").bindparams(c=codigo))
    op.add_column(
        "ventas", sa.Column("medio_pago", sa.VARCHAR(length=30), autoincrement=False, nullable=True)
    )
    # Una venta con dos medios vuelve con el de mayor valor
    op.execute(
        "UPDATE ventas v SET medio_pago = p.medio_pago FROM ("
        "  SELECT DISTINCT ON (venta_id) venta_id, medio_pago FROM pagos_venta"
        "  ORDER BY venta_id, valor DESC"
        ") p WHERE p.venta_id = v.id"
    )
    op.create_check_constraint(
        op.f("ck_ventas_medio_pago"),
        "ventas",
        "medio_pago IN ('EFECTIVO', 'NEQUI', 'DAVIPLATA', 'TRANSFERENCIA', 'TARJETA')",
    )
    op.create_check_constraint(
        op.f("ck_ventas_medio_pago_segun_forma"), "ventas", MEDIO_SEGUN_FORMA
    )
    op.drop_column("recibos_pago", "motivo_eliminacion")
    op.drop_column("recibos_pago", "eliminado_por")
    op.drop_column("recibos_pago", "eliminado_en")
    op.drop_column("empresa", "descuento_maximo_pct")
    op.drop_column("empresa", "ticket_objetivo")
    op.drop_column("empresa", "margen_objetivo_pct")
    op.drop_column("empresa", "meta_ventas_mensual")
    op.drop_index(op.f("ix_pagos_venta_venta_id"), table_name="pagos_venta")
    op.drop_table("pagos_venta")
    op.drop_index("ix_historial_precios_variante", table_name="historial_precios")
    op.drop_table("historial_precios")
