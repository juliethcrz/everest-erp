"""ordenes de compra y recepciones

Revisión: 91aafa367005
Anterior: 0cec2cb9dafb
Fecha: 2026-12-11 23:07:16.288226
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "91aafa367005"
down_revision: str | None = "0cec2cb9dafb"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ordenes_compra",
        sa.Column("numero", sa.String(length=20), nullable=False),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False),
        sa.Column("proveedor_id", sa.Uuid(), nullable=False),
        sa.Column("sede_id", sa.Uuid(), nullable=False),
        sa.Column("llegada_esperada", sa.Date(), nullable=True),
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
                "POR_LLEGAR",
                "RECIBIDA_A_MEDIAS",
                "CERRADA",
                "CANCELADA",
                name="estado_orden",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("desde_sugerencias", sa.Boolean(), nullable=False),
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
        sa.ForeignKeyConstraint(
            ["proveedor_id"], ["terceros.id"], name=op.f("fk_ordenes_compra_proveedor_id_terceros")
        ),
        sa.ForeignKeyConstraint(
            ["sede_id"], ["sedes.id"], name=op.f("fk_ordenes_compra_sede_id_sedes")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ordenes_compra")),
        sa.UniqueConstraint("numero", name=op.f("uq_ordenes_compra_numero")),
    )
    op.create_index(op.f("ix_ordenes_compra_fecha"), "ordenes_compra", ["fecha"], unique=False)
    op.create_index(
        op.f("ix_ordenes_compra_proveedor_id"), "ordenes_compra", ["proveedor_id"], unique=False
    )
    op.create_table(
        "items_orden_compra",
        sa.Column("orden_id", sa.Uuid(), nullable=False),
        sa.Column("variante_id", sa.Uuid(), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.Column("costo_acordado", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("cantidad_recibida", sa.Integer(), server_default="0", nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("cantidad > 0", name=op.f("ck_items_orden_compra_cantidad_positiva")),
        sa.CheckConstraint(
            "cantidad_recibida >= 0", name=op.f("ck_items_orden_compra_recibida_no_negativa")
        ),
        sa.CheckConstraint(
            "costo_acordado >= 0", name=op.f("ck_items_orden_compra_costo_no_negativo")
        ),
        sa.ForeignKeyConstraint(
            ["orden_id"],
            ["ordenes_compra.id"],
            name=op.f("fk_items_orden_compra_orden_id_ordenes_compra"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["variante_id"],
            ["variantes.id"],
            name=op.f("fk_items_orden_compra_variante_id_variantes"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_items_orden_compra")),
    )
    op.create_index(
        op.f("ix_items_orden_compra_orden_id"), "items_orden_compra", ["orden_id"], unique=False
    )
    op.add_column("compras", sa.Column("orden_id", sa.Uuid(), nullable=True))
    op.add_column("compras", sa.Column("factura_proveedor", sa.String(length=40), nullable=True))
    op.add_column("compras", sa.Column("transportadora", sa.String(length=80), nullable=True))
    op.add_column(
        "compras",
        sa.Column(
            "reparto_flete",
            sa.Enum(
                "POR_VALOR",
                "POR_UNIDADES",
                name="reparto_flete",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            server_default="POR_VALOR",
            nullable=False,
        ),
    )
    op.create_index(op.f("ix_compras_orden_id"), "compras", ["orden_id"], unique=False)
    op.create_foreign_key(
        op.f("fk_compras_orden_id_ordenes_compra"),
        "compras",
        "ordenes_compra",
        ["orden_id"],
        ["id"],
    )
    op.add_column(
        "items_compra",
        sa.Column("es_adicional", sa.Boolean(), server_default="false", nullable=False),
    )

    op.execute(
        "INSERT INTO secuencias (id, codigo, prefijo, siguiente) VALUES "
        "(gen_random_uuid(), 'ORDEN_COMPRA', 'OC', 1) ON CONFLICT (codigo) DO NOTHING"
    )
    # Lo que antes se llamaba compra es la recepción: los números nuevos salen como REC-
    op.execute("UPDATE secuencias SET prefijo = 'REC' WHERE codigo = 'COMPRA'")


def downgrade() -> None:
    op.execute("UPDATE secuencias SET prefijo = 'CMP' WHERE codigo = 'COMPRA'")
    op.execute("DELETE FROM secuencias WHERE codigo = 'ORDEN_COMPRA'")
    op.drop_column("items_compra", "es_adicional")
    op.drop_constraint(op.f("fk_compras_orden_id_ordenes_compra"), "compras", type_="foreignkey")
    op.drop_index(op.f("ix_compras_orden_id"), table_name="compras")
    op.drop_column("compras", "reparto_flete")
    op.drop_column("compras", "transportadora")
    op.drop_column("compras", "factura_proveedor")
    op.drop_column("compras", "orden_id")
    op.drop_index(op.f("ix_items_orden_compra_orden_id"), table_name="items_orden_compra")
    op.drop_table("items_orden_compra")
    op.drop_index(op.f("ix_ordenes_compra_proveedor_id"), table_name="ordenes_compra")
    op.drop_index(op.f("ix_ordenes_compra_fecha"), table_name="ordenes_compra")
    op.drop_table("ordenes_compra")
