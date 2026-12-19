"""terceros inventario compras ventas y cartera

Revisión: 4db3babc1c34
Anterior: 5469895a8a24
Fecha: 2026-12-10 20:06:34.267893
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "4db3babc1c34"
down_revision: str | None = "5469895a8a24"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "terceros",
        sa.Column("es_cliente", sa.Boolean(), nullable=False),
        sa.Column("es_proveedor", sa.Boolean(), nullable=False),
        sa.Column(
            "tipo_documento",
            sa.Enum(
                "CC",
                "CE",
                "NIT",
                "PASAPORTE",
                "TI",
                "SIN_IDENTIFICAR",
                name="tipo_documento",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("numero_documento", sa.String(length=20), nullable=True),
        sa.Column("nombre", sa.String(length=150), nullable=False),
        sa.Column("telefono", sa.String(length=30), nullable=True),
        sa.Column("correo", sa.String(length=120), nullable=True),
        sa.Column("direccion", sa.String(length=200), nullable=True),
        sa.Column("ciudad", sa.String(length=80), nullable=True),
        sa.Column(
            "segmento",
            sa.Enum(
                "NUEVO",
                "REGULAR",
                "FRECUENTE",
                "VIP",
                "EN_RIESGO",
                name="segmento",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("canal_origen", sa.String(length=40), nullable=True),
        sa.Column("notas", sa.String(length=1000), nullable=True),
        sa.Column("autoriza_tratamiento_datos", sa.Boolean(), nullable=False),
        sa.Column("fecha_autorizacion", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cupo_credito", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("dias_credito", sa.Integer(), nullable=False),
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
        sa.Column("activo", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_terceros")),
        sa.UniqueConstraint(
            "tipo_documento", "numero_documento", name=op.f("uq_terceros_tipo_documento")
        ),
    )
    op.create_index(op.f("ix_terceros_nombre"), "terceros", ["nombre"], unique=False)
    op.create_table(
        "compras",
        sa.Column("numero", sa.String(length=20), nullable=False),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False),
        sa.Column("proveedor_id", sa.Uuid(), nullable=False),
        sa.Column("sede_id", sa.Uuid(), nullable=False),
        sa.Column(
            "forma_pago",
            sa.Enum(
                "CONTADO",
                "CREDITO",
                name="forma_pago_compra",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column(
            "estado",
            sa.Enum(
                "REGISTRADA",
                "ANULADA",
                name="estado_compra",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("transporte", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("subtotal", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("total", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("observaciones", sa.String(length=500), nullable=True),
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
        sa.CheckConstraint("total >= 0", name=op.f("ck_compras_total_no_negativo")),
        sa.CheckConstraint("transporte >= 0", name=op.f("ck_compras_transporte_no_negativo")),
        sa.ForeignKeyConstraint(
            ["proveedor_id"], ["terceros.id"], name=op.f("fk_compras_proveedor_id_terceros")
        ),
        sa.ForeignKeyConstraint(["sede_id"], ["sedes.id"], name=op.f("fk_compras_sede_id_sedes")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_compras")),
        sa.UniqueConstraint("numero", name=op.f("uq_compras_numero")),
    )
    op.create_index(op.f("ix_compras_fecha"), "compras", ["fecha"], unique=False)
    op.create_index(op.f("ix_compras_proveedor_id"), "compras", ["proveedor_id"], unique=False)
    op.create_table(
        "ventas",
        sa.Column("numero", sa.String(length=20), nullable=False),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cliente_id", sa.Uuid(), nullable=False),
        sa.Column("sede_id", sa.Uuid(), nullable=False),
        sa.Column(
            "forma_pago",
            sa.Enum(
                "CONTADO",
                "CREDITO",
                name="forma_pago",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            nullable=False,
        ),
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
            nullable=True,
        ),
        sa.Column(
            "estado",
            sa.Enum(
                "CONFIRMADA",
                "ANULADA",
                name="estado_venta",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("subtotal", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("descuento", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("iva", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("total", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("costo_total", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("clave_idempotencia", sa.String(length=64), nullable=False),
        sa.Column(
            "cliente_tipo_documento",
            sa.Enum(
                "CC",
                "CE",
                "NIT",
                "PASAPORTE",
                "TI",
                "SIN_IDENTIFICAR",
                name="tipo_documento",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("cliente_numero_documento", sa.String(length=20), nullable=True),
        sa.Column("cliente_nombre", sa.String(length=150), nullable=False),
        sa.Column("observaciones", sa.String(length=500), nullable=True),
        sa.Column("anulada_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("anulada_por", sa.Uuid(), nullable=True),
        sa.Column("motivo_anulacion", sa.String(length=300), nullable=True),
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
            "(forma_pago = 'CONTADO' AND medio_pago IS NOT NULL) OR (forma_pago = 'CREDITO' AND medio_pago IS NULL)",
            name=op.f("ck_ventas_medio_pago_segun_forma"),
        ),
        sa.CheckConstraint("descuento >= 0", name=op.f("ck_ventas_descuento_no_negativo")),
        sa.CheckConstraint("total >= 0", name=op.f("ck_ventas_total_no_negativo")),
        sa.ForeignKeyConstraint(
            ["cliente_id"], ["terceros.id"], name=op.f("fk_ventas_cliente_id_terceros")
        ),
        sa.ForeignKeyConstraint(["sede_id"], ["sedes.id"], name=op.f("fk_ventas_sede_id_sedes")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ventas")),
        sa.UniqueConstraint("clave_idempotencia", name=op.f("uq_ventas_clave_idempotencia")),
        sa.UniqueConstraint("numero", name=op.f("uq_ventas_numero")),
    )
    op.create_index("ix_ventas_cliente_fecha", "ventas", ["cliente_id", "fecha"], unique=False)
    op.create_index(op.f("ix_ventas_fecha"), "ventas", ["fecha"], unique=False)
    op.create_table(
        "cuentas_por_cobrar",
        sa.Column("venta_id", sa.Uuid(), nullable=False),
        sa.Column("cliente_id", sa.Uuid(), nullable=False),
        sa.Column("valor_inicial", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("saldo", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("fecha_vencimiento", sa.Date(), nullable=False),
        sa.Column(
            "estado",
            sa.Enum(
                "PENDIENTE",
                "PAGADA",
                "ANULADA",
                name="estado_cuenta",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            nullable=False,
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
        sa.CheckConstraint(
            "saldo >= 0 AND saldo <= valor_inicial", name=op.f("ck_cuentas_por_cobrar_saldo_valido")
        ),
        sa.CheckConstraint("valor_inicial > 0", name=op.f("ck_cuentas_por_cobrar_valor_positivo")),
        sa.ForeignKeyConstraint(
            ["cliente_id"], ["terceros.id"], name=op.f("fk_cuentas_por_cobrar_cliente_id_terceros")
        ),
        sa.ForeignKeyConstraint(
            ["venta_id"], ["ventas.id"], name=op.f("fk_cuentas_por_cobrar_venta_id_ventas")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cuentas_por_cobrar")),
        sa.UniqueConstraint("venta_id", name=op.f("uq_cuentas_por_cobrar_venta_id")),
    )
    op.create_index(
        "ix_cuentas_cliente_estado", "cuentas_por_cobrar", ["cliente_id", "estado"], unique=False
    )
    op.create_index(
        op.f("ix_cuentas_por_cobrar_fecha_vencimiento"),
        "cuentas_por_cobrar",
        ["fecha_vencimiento"],
        unique=False,
    )
    op.create_table(
        "abonos",
        sa.Column("cuenta_id", sa.Uuid(), nullable=False),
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
        sa.CheckConstraint("valor > 0", name=op.f("ck_abonos_valor_positivo")),
        sa.ForeignKeyConstraint(
            ["cuenta_id"],
            ["cuentas_por_cobrar.id"],
            name=op.f("fk_abonos_cuenta_id_cuentas_por_cobrar"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_abonos")),
        sa.UniqueConstraint("clave_idempotencia", name=op.f("uq_abonos_clave_idempotencia")),
    )
    op.create_index(op.f("ix_abonos_cuenta_id"), "abonos", ["cuenta_id"], unique=False)
    op.create_table(
        "items_compra",
        sa.Column("compra_id", sa.Uuid(), nullable=False),
        sa.Column("variante_id", sa.Uuid(), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.Column("costo_unitario", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("costo_unitario_final", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("total", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("cantidad > 0", name=op.f("ck_items_compra_cantidad_positiva")),
        sa.CheckConstraint("costo_unitario >= 0", name=op.f("ck_items_compra_costo_no_negativo")),
        sa.ForeignKeyConstraint(
            ["compra_id"],
            ["compras.id"],
            name=op.f("fk_items_compra_compra_id_compras"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["variante_id"], ["variantes.id"], name=op.f("fk_items_compra_variante_id_variantes")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_items_compra")),
    )
    op.create_index(op.f("ix_items_compra_compra_id"), "items_compra", ["compra_id"], unique=False)
    op.create_index(
        op.f("ix_items_compra_variante_id"), "items_compra", ["variante_id"], unique=False
    )
    op.create_table(
        "items_venta",
        sa.Column("venta_id", sa.Uuid(), nullable=False),
        sa.Column("variante_id", sa.Uuid(), nullable=False),
        sa.Column("sku", sa.String(length=40), nullable=False),
        sa.Column("descripcion", sa.String(length=200), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.Column("precio_unitario", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("descuento", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("iva_pct", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("iva_valor", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("total", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("costo_total", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("cantidad > 0", name=op.f("ck_items_venta_cantidad_positiva")),
        sa.CheckConstraint("descuento >= 0", name=op.f("ck_items_venta_descuento_no_negativo")),
        sa.CheckConstraint("precio_unitario >= 0", name=op.f("ck_items_venta_precio_no_negativo")),
        sa.ForeignKeyConstraint(
            ["variante_id"], ["variantes.id"], name=op.f("fk_items_venta_variante_id_variantes")
        ),
        sa.ForeignKeyConstraint(
            ["venta_id"],
            ["ventas.id"],
            name=op.f("fk_items_venta_venta_id_ventas"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_items_venta")),
    )
    op.create_index(
        op.f("ix_items_venta_variante_id"), "items_venta", ["variante_id"], unique=False
    )
    op.create_index(op.f("ix_items_venta_venta_id"), "items_venta", ["venta_id"], unique=False)
    op.create_table(
        "lotes",
        sa.Column("variante_id", sa.Uuid(), nullable=False),
        sa.Column("sede_id", sa.Uuid(), nullable=False),
        sa.Column("fecha_entrada", sa.DateTime(timezone=True), nullable=False),
        sa.Column("costo_unitario", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("cantidad_inicial", sa.Integer(), nullable=False),
        sa.Column("cantidad_disponible", sa.Integer(), nullable=False),
        sa.Column("origen_tipo", sa.String(length=20), nullable=False),
        sa.Column("origen_id", sa.Uuid(), nullable=True),
        sa.Column("creado_por", sa.Uuid(), nullable=True),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "cantidad_disponible <= cantidad_inicial", name=op.f("ck_lotes_disponible_no_excede")
        ),
        sa.CheckConstraint(
            "cantidad_disponible >= 0", name=op.f("ck_lotes_disponible_no_negativo")
        ),
        sa.CheckConstraint("cantidad_inicial > 0", name=op.f("ck_lotes_inicial_positiva")),
        sa.CheckConstraint("costo_unitario >= 0", name=op.f("ck_lotes_costo_no_negativo")),
        sa.ForeignKeyConstraint(["sede_id"], ["sedes.id"], name=op.f("fk_lotes_sede_id_sedes")),
        sa.ForeignKeyConstraint(
            ["variante_id"], ["variantes.id"], name=op.f("fk_lotes_variante_id_variantes")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lotes")),
    )
    op.create_index(
        "ix_lotes_peps", "lotes", ["variante_id", "sede_id", "fecha_entrada"], unique=False
    )
    op.create_table(
        "movimientos_inventario",
        sa.Column("variante_id", sa.Uuid(), nullable=False),
        sa.Column("sede_id", sa.Uuid(), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum(
                "ENTRADA_COMPRA",
                "ENTRADA_AJUSTE",
                "ENTRADA_SALDO_INICIAL",
                "ENTRADA_ANULACION_VENTA",
                "SALIDA_VENTA",
                "SALIDA_AJUSTE",
                "SALIDA_ANULACION_COMPRA",
                name="tipo_movimiento",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.Column("costo_total", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("documento_tipo", sa.String(length=20), nullable=True),
        sa.Column("documento_id", sa.Uuid(), nullable=True),
        sa.Column("observaciones", sa.String(length=300), nullable=True),
        sa.Column("creado_por", sa.Uuid(), nullable=True),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "cantidad > 0", name=op.f("ck_movimientos_inventario_cantidad_positiva")
        ),
        sa.ForeignKeyConstraint(
            ["sede_id"], ["sedes.id"], name=op.f("fk_movimientos_inventario_sede_id_sedes")
        ),
        sa.ForeignKeyConstraint(
            ["variante_id"],
            ["variantes.id"],
            name=op.f("fk_movimientos_inventario_variante_id_variantes"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_movimientos_inventario")),
    )
    op.create_index(
        "ix_movimientos_documento",
        "movimientos_inventario",
        ["documento_tipo", "documento_id"],
        unique=False,
    )
    op.create_index(
        "ix_movimientos_variante_fecha",
        "movimientos_inventario",
        ["variante_id", "sede_id", "fecha"],
        unique=False,
    )
    op.create_table(
        "movimientos_lotes",
        sa.Column("movimiento_id", sa.Uuid(), nullable=False),
        sa.Column("lote_id", sa.Uuid(), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.Column("costo_unitario", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("cantidad > 0", name=op.f("ck_movimientos_lotes_cantidad_positiva")),
        sa.ForeignKeyConstraint(
            ["lote_id"], ["lotes.id"], name=op.f("fk_movimientos_lotes_lote_id_lotes")
        ),
        sa.ForeignKeyConstraint(
            ["movimiento_id"],
            ["movimientos_inventario.id"],
            name=op.f("fk_movimientos_lotes_movimiento_id_movimientos_inventario"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_movimientos_lotes")),
    )
    op.create_index(
        op.f("ix_movimientos_lotes_lote_id"), "movimientos_lotes", ["lote_id"], unique=False
    )
    op.create_index(
        op.f("ix_movimientos_lotes_movimiento_id"),
        "movimientos_lotes",
        ["movimiento_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_movimientos_lotes_movimiento_id"), table_name="movimientos_lotes")
    op.drop_index(op.f("ix_movimientos_lotes_lote_id"), table_name="movimientos_lotes")
    op.drop_table("movimientos_lotes")
    op.drop_index("ix_movimientos_variante_fecha", table_name="movimientos_inventario")
    op.drop_index("ix_movimientos_documento", table_name="movimientos_inventario")
    op.drop_table("movimientos_inventario")
    op.drop_index("ix_lotes_peps", table_name="lotes")
    op.drop_table("lotes")
    op.drop_index(op.f("ix_items_venta_venta_id"), table_name="items_venta")
    op.drop_index(op.f("ix_items_venta_variante_id"), table_name="items_venta")
    op.drop_table("items_venta")
    op.drop_index(op.f("ix_items_compra_variante_id"), table_name="items_compra")
    op.drop_index(op.f("ix_items_compra_compra_id"), table_name="items_compra")
    op.drop_table("items_compra")
    op.drop_index(op.f("ix_abonos_cuenta_id"), table_name="abonos")
    op.drop_table("abonos")
    op.drop_index(op.f("ix_cuentas_por_cobrar_fecha_vencimiento"), table_name="cuentas_por_cobrar")
    op.drop_index("ix_cuentas_cliente_estado", table_name="cuentas_por_cobrar")
    op.drop_table("cuentas_por_cobrar")
    op.drop_index(op.f("ix_ventas_fecha"), table_name="ventas")
    op.drop_index("ix_ventas_cliente_fecha", table_name="ventas")
    op.drop_table("ventas")
    op.drop_index(op.f("ix_compras_proveedor_id"), table_name="compras")
    op.drop_index(op.f("ix_compras_fecha"), table_name="compras")
    op.drop_table("compras")
    op.drop_index(op.f("ix_terceros_nombre"), table_name="terceros")
    op.drop_table("terceros")
