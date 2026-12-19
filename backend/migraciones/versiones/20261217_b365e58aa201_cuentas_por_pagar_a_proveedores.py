"""cuentas por pagar a proveedores

Revisión: b365e58aa201
Anterior: 2205af24397c
Fecha: 2026-12-17 16:19:53.795446
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b365e58aa201"
down_revision: str | None = "2205af24397c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PERMISO = "compras.pagar"


def upgrade() -> None:
    op.create_table(
        "cuentas_por_pagar",
        sa.Column("compra_id", sa.Uuid(), nullable=False),
        sa.Column("proveedor_id", sa.Uuid(), nullable=False),
        sa.Column("valor_inicial", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("saldo", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("fecha_vencimiento", sa.Date(), nullable=False),
        sa.Column(
            "estado",
            sa.Enum(
                "PENDIENTE",
                "PAGADA",
                "ANULADA",
                name="estado_cuenta_por_pagar",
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
            "saldo BETWEEN 0 AND valor_inicial", name=op.f("ck_cuentas_por_pagar_saldo_valido")
        ),
        sa.ForeignKeyConstraint(
            ["compra_id"], ["compras.id"], name=op.f("fk_cuentas_por_pagar_compra_id_compras")
        ),
        sa.ForeignKeyConstraint(
            ["proveedor_id"],
            ["terceros.id"],
            name=op.f("fk_cuentas_por_pagar_proveedor_id_terceros"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cuentas_por_pagar")),
        sa.UniqueConstraint("compra_id", name=op.f("uq_cuentas_por_pagar_compra_id")),
    )
    op.create_index(
        "ix_cuentas_por_pagar_pendientes",
        "cuentas_por_pagar",
        ["estado", "fecha_vencimiento"],
        unique=False,
    )
    op.create_index(
        op.f("ix_cuentas_por_pagar_proveedor_id"),
        "cuentas_por_pagar",
        ["proveedor_id"],
        unique=False,
    )
    op.create_table(
        "pagos_proveedor",
        sa.Column("numero", sa.String(length=20), nullable=False),
        sa.Column("cuenta_id", sa.Uuid(), nullable=False),
        sa.Column("proveedor_id", sa.Uuid(), nullable=False),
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
                name="medio_pago_proveedor",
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
        sa.Column("anulado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("anulado_por", sa.Uuid(), nullable=True),
        sa.Column("motivo_anulacion", sa.String(length=300), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("valor > 0", name=op.f("ck_pagos_proveedor_valor_positivo")),
        sa.ForeignKeyConstraint(
            ["cuenta_id"],
            ["cuentas_por_pagar.id"],
            name=op.f("fk_pagos_proveedor_cuenta_id_cuentas_por_pagar"),
        ),
        sa.ForeignKeyConstraint(
            ["proveedor_id"], ["terceros.id"], name=op.f("fk_pagos_proveedor_proveedor_id_terceros")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pagos_proveedor")),
        sa.UniqueConstraint(
            "clave_idempotencia", name=op.f("uq_pagos_proveedor_clave_idempotencia")
        ),
        sa.UniqueConstraint("numero", name=op.f("uq_pagos_proveedor_numero")),
    )
    op.create_index(
        op.f("ix_pagos_proveedor_cuenta_id"), "pagos_proveedor", ["cuenta_id"], unique=False
    )
    op.create_index(op.f("ix_pagos_proveedor_fecha"), "pagos_proveedor", ["fecha"], unique=False)
    op.create_index(
        op.f("ix_pagos_proveedor_proveedor_id"), "pagos_proveedor", ["proveedor_id"], unique=False
    )
    op.add_column(
        "devoluciones_compra",
        sa.Column(
            "aplicado_a_deuda",
            sa.Numeric(precision=14, scale=2),
            server_default="0",
            nullable=False,
        ),
    )

    # Las compras a crédito que ya existían abren su cuenta como no pagadas: si ya se
    # abonó algo, se registra el pago desde la pantalla de cuentas por pagar
    op.execute(
        "INSERT INTO cuentas_por_pagar "
        "(id, compra_id, proveedor_id, valor_inicial, saldo, fecha_vencimiento, estado) "
        "SELECT gen_random_uuid(), c.id, c.proveedor_id, c.total - c.saldo_aplicado, "
        "c.total - c.saldo_aplicado, "
        "(c.fecha AT TIME ZONE 'America/Bogota')::date + t.dias_credito, 'PENDIENTE' "
        "FROM compras c JOIN terceros t ON t.id = c.proveedor_id "
        "WHERE c.forma_pago = 'CREDITO' AND c.estado = 'REGISTRADA' "
        "AND c.total > c.saldo_aplicado"
    )
    op.execute(
        "INSERT INTO secuencias (id, codigo, prefijo, siguiente) "
        "VALUES (gen_random_uuid(), 'PAGO_PROVEEDOR', 'PGP', 1) ON CONFLICT (codigo) DO NOTHING"
    )
    op.execute(
        "INSERT INTO permisos (id, codigo, descripcion) VALUES (gen_random_uuid(), "
        f"'{PERMISO}', 'Consultar y pagar las cuentas por pagar a proveedores') "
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
    op.execute("DELETE FROM secuencias WHERE codigo = 'PAGO_PROVEEDOR'")
    op.drop_column("devoluciones_compra", "aplicado_a_deuda")
    op.drop_index(op.f("ix_pagos_proveedor_proveedor_id"), table_name="pagos_proveedor")
    op.drop_index(op.f("ix_pagos_proveedor_fecha"), table_name="pagos_proveedor")
    op.drop_index(op.f("ix_pagos_proveedor_cuenta_id"), table_name="pagos_proveedor")
    op.drop_table("pagos_proveedor")
    op.drop_index(op.f("ix_cuentas_por_pagar_proveedor_id"), table_name="cuentas_por_pagar")
    op.drop_index("ix_cuentas_por_pagar_pendientes", table_name="cuentas_por_pagar")
    op.drop_table("cuentas_por_pagar")
