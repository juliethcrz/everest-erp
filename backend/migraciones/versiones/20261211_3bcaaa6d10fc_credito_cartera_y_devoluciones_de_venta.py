"""credito cartera y devoluciones de venta

Revisión: 3bcaaa6d10fc
Anterior: 4db87e6d821f
Fecha: 2026-12-11 21:14:52.260117
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "3bcaaa6d10fc"
down_revision: str | None = "4db87e6d821f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MEDIOS = "'EFECTIVO', 'NEQUI', 'DAVIPLATA', 'TRANSFERENCIA', 'TARJETA'"
SECUENCIAS = [("RECIBO", "RC"), ("DEVOLUCION_VENTA", "DVV")]
PERMISO = "cartera.exceder_cupo"
MEDIO_SEGUN_FORMA_ANTES = (
    "(forma_pago = 'CONTADO' AND medio_pago IS NOT NULL) "
    "OR (forma_pago = 'CREDITO' AND medio_pago IS NULL)"
)
# Una venta de contado pagada toda con saldo a favor no necesita medio de pago
MEDIO_SEGUN_FORMA = (
    "(forma_pago = 'CONTADO' AND (medio_pago IS NOT NULL OR saldo_aplicado = total)) "
    "OR (forma_pago = 'CREDITO' AND medio_pago IS NULL)"
)


def _medio_segun_forma(condicion: str) -> None:
    op.drop_constraint(op.f("ck_ventas_medio_pago_segun_forma"), "ventas")
    op.create_check_constraint(op.f("ck_ventas_medio_pago_segun_forma"), "ventas", condicion)


def upgrade() -> None:
    op.create_table(
        "movimientos_saldo_cliente",
        sa.Column("cliente_id", sa.Uuid(), nullable=False),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum(
                "ABONO_DEVOLUCION",
                "USO_EN_VENTA",
                "REINTEGRO_ANULACION",
                name="tipo_movimiento_saldo_cliente",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("valor", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("documento_tipo", sa.String(length=20), nullable=False),
        sa.Column("documento_id", sa.Uuid(), nullable=False),
        sa.Column("creado_por", sa.Uuid(), nullable=True),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("valor <> 0", name=op.f("ck_movimientos_saldo_cliente_valor_no_cero")),
        sa.ForeignKeyConstraint(
            ["cliente_id"],
            ["terceros.id"],
            name=op.f("fk_movimientos_saldo_cliente_cliente_id_terceros"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_movimientos_saldo_cliente")),
    )
    op.create_index(
        "ix_saldo_cliente_fecha", "movimientos_saldo_cliente", ["cliente_id", "fecha"], unique=False
    )
    op.create_table(
        "recibos_pago",
        sa.Column("numero", sa.String(length=20), nullable=False),
        sa.Column("cliente_id", sa.Uuid(), nullable=False),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valor", sa.Numeric(precision=14, scale=2), nullable=False),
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
        sa.Column("referencia", sa.String(length=60), nullable=True),
        sa.Column("clave_idempotencia", sa.String(length=64), nullable=False),
        sa.Column("creado_por", sa.Uuid(), nullable=True),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("valor > 0", name=op.f("ck_recibos_pago_valor_positivo")),
        sa.ForeignKeyConstraint(
            ["cliente_id"], ["terceros.id"], name=op.f("fk_recibos_pago_cliente_id_terceros")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recibos_pago")),
        sa.UniqueConstraint("clave_idempotencia", name=op.f("uq_recibos_pago_clave_idempotencia")),
        sa.UniqueConstraint("numero", name=op.f("uq_recibos_pago_numero")),
    )
    op.create_index(
        "ix_recibos_cliente_fecha", "recibos_pago", ["cliente_id", "fecha"], unique=False
    )
    op.create_table(
        "devoluciones_venta",
        sa.Column("numero", sa.String(length=20), nullable=False),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False),
        sa.Column("venta_id", sa.Uuid(), nullable=False),
        sa.Column("cliente_id", sa.Uuid(), nullable=False),
        sa.Column("motivo", sa.String(length=300), nullable=False),
        sa.Column("valor", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("iva", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("costo", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("aplicado_a_deuda", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column(
            "forma_reintegro",
            sa.Enum(
                "SALDO_A_FAVOR",
                "REEMBOLSO",
                name="forma_reintegro",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            nullable=True,
        ),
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
        sa.CheckConstraint(
            "aplicado_a_deuda >= 0 AND aplicado_a_deuda <= valor",
            name=op.f("ck_devoluciones_venta_aplicado_valido"),
        ),
        sa.CheckConstraint("valor > 0", name=op.f("ck_devoluciones_venta_valor_positivo")),
        sa.ForeignKeyConstraint(
            ["cliente_id"], ["terceros.id"], name=op.f("fk_devoluciones_venta_cliente_id_terceros")
        ),
        sa.ForeignKeyConstraint(
            ["venta_id"], ["ventas.id"], name=op.f("fk_devoluciones_venta_venta_id_ventas")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_devoluciones_venta")),
        sa.UniqueConstraint("numero", name=op.f("uq_devoluciones_venta_numero")),
    )
    op.create_index(
        op.f("ix_devoluciones_venta_cliente_id"), "devoluciones_venta", ["cliente_id"], unique=False
    )
    op.create_index(
        op.f("ix_devoluciones_venta_venta_id"), "devoluciones_venta", ["venta_id"], unique=False
    )
    op.create_table(
        "items_devolucion_venta",
        sa.Column("devolucion_id", sa.Uuid(), nullable=False),
        sa.Column("item_venta_id", sa.Uuid(), nullable=False),
        sa.Column("variante_id", sa.Uuid(), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.Column("valor", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("iva", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("costo", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "cantidad > 0", name=op.f("ck_items_devolucion_venta_cantidad_positiva")
        ),
        sa.ForeignKeyConstraint(
            ["devolucion_id"],
            ["devoluciones_venta.id"],
            name=op.f("fk_items_devolucion_venta_devolucion_id_devoluciones_venta"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["item_venta_id"],
            ["items_venta.id"],
            name=op.f("fk_items_devolucion_venta_item_venta_id_items_venta"),
        ),
        sa.ForeignKeyConstraint(
            ["variante_id"],
            ["variantes.id"],
            name=op.f("fk_items_devolucion_venta_variante_id_variantes"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_items_devolucion_venta")),
    )
    op.create_index(
        op.f("ix_items_devolucion_venta_devolucion_id"),
        "items_devolucion_venta",
        ["devolucion_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_items_devolucion_venta_item_venta_id"),
        "items_devolucion_venta",
        ["item_venta_id"],
        unique=False,
    )
    op.add_column("abonos", sa.Column("recibo_id", sa.Uuid(), nullable=False))
    op.drop_constraint(op.f("uq_abonos_clave_idempotencia"), "abonos", type_="unique")
    op.create_index(op.f("ix_abonos_recibo_id"), "abonos", ["recibo_id"], unique=False)
    op.create_foreign_key(
        op.f("fk_abonos_recibo_id_recibos_pago"),
        "abonos",
        "recibos_pago",
        ["recibo_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.drop_column("abonos", "referencia")
    op.drop_column("abonos", "medio_pago")
    op.drop_column("abonos", "clave_idempotencia")
    op.drop_column("abonos", "creado_por")
    op.drop_column("abonos", "creado_en")
    op.add_column(
        "ventas",
        sa.Column(
            "saldo_aplicado", sa.Numeric(precision=14, scale=2), server_default="0", nullable=False
        ),
    )
    op.create_check_constraint(
        op.f("ck_ventas_saldo_aplicado_valido"), "ventas", "saldo_aplicado BETWEEN 0 AND total"
    )
    _medio_segun_forma(MEDIO_SEGUN_FORMA)

    for codigo, prefijo in SECUENCIAS:
        op.execute(
            "INSERT INTO secuencias (id, codigo, prefijo, siguiente) VALUES "
            f"(gen_random_uuid(), '{codigo}', '{prefijo}', 1) ON CONFLICT (codigo) DO NOTHING"
        )
    op.execute(
        "INSERT INTO permisos (id, codigo, descripcion) VALUES "
        f"(gen_random_uuid(), '{PERMISO}', 'Vender a crédito por encima del cupo del cliente') "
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
        "DELETE FROM roles_permisos WHERE permiso_id IN "
        f"(SELECT id FROM permisos WHERE codigo = '{PERMISO}')"
    )
    op.execute(f"DELETE FROM permisos WHERE codigo = '{PERMISO}'")
    codigos = ", ".join(f"'{codigo}'" for codigo, _ in SECUENCIAS)
    op.execute(f"DELETE FROM secuencias WHERE codigo IN ({codigos})")
    _medio_segun_forma(MEDIO_SEGUN_FORMA_ANTES)
    op.drop_constraint(op.f("ck_ventas_saldo_aplicado_valido"), "ventas")
    op.drop_column("ventas", "saldo_aplicado")
    op.add_column(
        "abonos",
        sa.Column(
            "creado_en",
            postgresql.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            autoincrement=False,
            nullable=False,
        ),
    )
    op.add_column("abonos", sa.Column("creado_por", sa.UUID(), autoincrement=False, nullable=True))
    op.add_column(
        "abonos",
        sa.Column("clave_idempotencia", sa.VARCHAR(length=64), autoincrement=False, nullable=False),
    )
    op.add_column(
        "abonos",
        sa.Column("medio_pago", sa.VARCHAR(length=30), autoincrement=False, nullable=False),
    )
    op.create_check_constraint(op.f("ck_abonos_medio_pago"), "abonos", f"medio_pago IN ({MEDIOS})")
    op.add_column(
        "abonos", sa.Column("referencia", sa.VARCHAR(length=60), autoincrement=False, nullable=True)
    )
    op.drop_constraint(op.f("fk_abonos_recibo_id_recibos_pago"), "abonos", type_="foreignkey")
    op.drop_index(op.f("ix_abonos_recibo_id"), table_name="abonos")
    op.create_unique_constraint(
        op.f("uq_abonos_clave_idempotencia"),
        "abonos",
        ["clave_idempotencia"],
        postgresql_nulls_not_distinct=False,
    )
    op.drop_column("abonos", "recibo_id")
    op.drop_index(
        op.f("ix_items_devolucion_venta_item_venta_id"), table_name="items_devolucion_venta"
    )
    op.drop_index(
        op.f("ix_items_devolucion_venta_devolucion_id"), table_name="items_devolucion_venta"
    )
    op.drop_table("items_devolucion_venta")
    op.drop_index(op.f("ix_devoluciones_venta_venta_id"), table_name="devoluciones_venta")
    op.drop_index(op.f("ix_devoluciones_venta_cliente_id"), table_name="devoluciones_venta")
    op.drop_table("devoluciones_venta")
    op.drop_index("ix_recibos_cliente_fecha", table_name="recibos_pago")
    op.drop_table("recibos_pago")
    op.drop_index("ix_saldo_cliente_fecha", table_name="movimientos_saldo_cliente")
    op.drop_table("movimientos_saldo_cliente")
