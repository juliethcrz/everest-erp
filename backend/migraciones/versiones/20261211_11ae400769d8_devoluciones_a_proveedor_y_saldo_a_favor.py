"""devoluciones a proveedor y saldo a favor

Revisión: 11ae400769d8
Anterior: 4db3babc1c34
Fecha: 2026-12-11 20:24:25.539191
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

TIPOS_ANTES = [
    "ENTRADA_COMPRA",
    "ENTRADA_AJUSTE",
    "ENTRADA_SALDO_INICIAL",
    "ENTRADA_ANULACION_VENTA",
    "SALIDA_VENTA",
    "SALIDA_AJUSTE",
    "SALIDA_ANULACION_COMPRA",
]
TIPOS_NUEVOS = ["ENTRADA_DEVOLUCION_VENTA", "SALIDA_DEVOLUCION_PROVEEDOR"]


def _check_tipos(tipos: list[str]) -> None:
    # Alembic no detecta valores nuevos en un enum guardado como texto: el CHECK se rehace a mano
    op.drop_constraint(op.f("ck_movimientos_inventario_tipo_movimiento"), "movimientos_inventario")
    lista = ", ".join(f"'{t}'" for t in tipos)
    op.create_check_constraint(
        op.f("ck_movimientos_inventario_tipo_movimiento"),
        "movimientos_inventario",
        f"tipo IN ({lista})",
    )


revision: str = "11ae400769d8"
down_revision: str | None = "4db3babc1c34"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "movimientos_saldo_proveedor",
        sa.Column("proveedor_id", sa.Uuid(), nullable=False),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum(
                "ABONO_DEVOLUCION",
                "USO_EN_COMPRA",
                "REINTEGRO_ANULACION",
                name="tipo_movimiento_saldo",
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
        sa.CheckConstraint("valor <> 0", name=op.f("ck_movimientos_saldo_proveedor_valor_no_cero")),
        sa.ForeignKeyConstraint(
            ["proveedor_id"],
            ["terceros.id"],
            name=op.f("fk_movimientos_saldo_proveedor_proveedor_id_terceros"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_movimientos_saldo_proveedor")),
    )
    op.create_index(
        "ix_saldo_proveedor_fecha",
        "movimientos_saldo_proveedor",
        ["proveedor_id", "fecha"],
        unique=False,
    )
    op.create_table(
        "devoluciones_compra",
        sa.Column("numero", sa.String(length=20), nullable=False),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False),
        sa.Column("compra_id", sa.Uuid(), nullable=False),
        sa.Column("proveedor_id", sa.Uuid(), nullable=False),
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
            nullable=False,
        ),
        sa.Column("motivo", sa.String(length=300), nullable=False),
        sa.Column("valor", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("costo_inventario", sa.Numeric(precision=14, scale=2), nullable=False),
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
        sa.CheckConstraint("valor > 0", name=op.f("ck_devoluciones_compra_valor_positivo")),
        sa.ForeignKeyConstraint(
            ["compra_id"], ["compras.id"], name=op.f("fk_devoluciones_compra_compra_id_compras")
        ),
        sa.ForeignKeyConstraint(
            ["proveedor_id"],
            ["terceros.id"],
            name=op.f("fk_devoluciones_compra_proveedor_id_terceros"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_devoluciones_compra")),
        sa.UniqueConstraint("numero", name=op.f("uq_devoluciones_compra_numero")),
    )
    op.create_index(
        op.f("ix_devoluciones_compra_compra_id"), "devoluciones_compra", ["compra_id"], unique=False
    )
    op.create_index(
        op.f("ix_devoluciones_compra_proveedor_id"),
        "devoluciones_compra",
        ["proveedor_id"],
        unique=False,
    )
    op.create_table(
        "items_devolucion_compra",
        sa.Column("devolucion_id", sa.Uuid(), nullable=False),
        sa.Column("variante_id", sa.Uuid(), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.Column("costo_unitario", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("costo_unitario_final", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "cantidad > 0", name=op.f("ck_items_devolucion_compra_cantidad_positiva")
        ),
        sa.ForeignKeyConstraint(
            ["devolucion_id"],
            ["devoluciones_compra.id"],
            name=op.f("fk_items_devolucion_compra_devolucion_id_devoluciones_compra"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["variante_id"],
            ["variantes.id"],
            name=op.f("fk_items_devolucion_compra_variante_id_variantes"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_items_devolucion_compra")),
    )
    op.create_index(
        op.f("ix_items_devolucion_compra_devolucion_id"),
        "items_devolucion_compra",
        ["devolucion_id"],
        unique=False,
    )
    op.add_column(
        "compras",
        sa.Column(
            "saldo_aplicado", sa.Numeric(precision=14, scale=2), server_default="0", nullable=False
        ),
    )
    op.create_check_constraint(
        op.f("ck_compras_saldo_aplicado_valido"), "compras", "saldo_aplicado BETWEEN 0 AND total"
    )
    _check_tipos(TIPOS_ANTES + TIPOS_NUEVOS)
    # El consecutivo de las devoluciones se crea aquí para que exista en toda base migrada
    op.execute(
        "INSERT INTO secuencias (id, codigo, prefijo, siguiente) "
        "VALUES (gen_random_uuid(), 'DEVOLUCION_COMPRA', 'DVC', 1) ON CONFLICT (codigo) DO NOTHING"
    )


def downgrade() -> None:
    op.execute("DELETE FROM secuencias WHERE codigo = 'DEVOLUCION_COMPRA'")
    _check_tipos(TIPOS_ANTES)
    op.drop_constraint(op.f("ck_compras_saldo_aplicado_valido"), "compras")
    op.drop_column("compras", "saldo_aplicado")
    op.drop_index(
        op.f("ix_items_devolucion_compra_devolucion_id"), table_name="items_devolucion_compra"
    )
    op.drop_table("items_devolucion_compra")
    op.drop_index(op.f("ix_devoluciones_compra_proveedor_id"), table_name="devoluciones_compra")
    op.drop_index(op.f("ix_devoluciones_compra_compra_id"), table_name="devoluciones_compra")
    op.drop_table("devoluciones_compra")
    op.drop_index("ix_saldo_proveedor_fecha", table_name="movimientos_saldo_proveedor")
    op.drop_table("movimientos_saldo_proveedor")
