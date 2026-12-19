"""gastos fijos variables y presupuesto

Revisión: 6cb6b068d4fa
Anterior: 91aafa367005
Fecha: 2026-12-11 23:24:33.047423
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "6cb6b068d4fa"
down_revision: str | None = "91aafa367005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Las categorías de la pantalla de Gastos. No hay categoría para la mercancía, su flete ni
# los pagos a proveedores: no son gastos, y así nadie los registra aquí por error
CATEGORIAS = [
    ("Sueldos", "ADMINISTRATIVO"),
    ("Arriendo del local", "ADMINISTRATIVO"),
    ("Servicios", "ADMINISTRATIVO"),
    ("Transporte y domicilios", "OPERATIVO"),
    ("Publicidad", "MARKETING"),
    ("Empaques y bolsas", "OPERATIVO"),
    ("Bancarios", "FINANCIERO"),
    ("Otros", "EXTRAORDINARIO"),
]
PERMISOS = {
    "gastos.ver": "Consultar gastos, presupuesto y utilidad",
    "gastos.registrar": "Registrar y anular gastos, gastos fijos y presupuesto",
}


def upgrade() -> None:
    op.create_table(
        "categorias_gasto",
        sa.Column("nombre", sa.String(length=60), nullable=False),
        sa.Column(
            "grupo",
            sa.Enum(
                "OPERATIVO",
                "ADMINISTRATIVO",
                "MARKETING",
                "FINANCIERO",
                "EXTRAORDINARIO",
                name="grupo_gasto",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_categorias_gasto")),
        sa.UniqueConstraint("nombre", name=op.f("uq_categorias_gasto_nombre")),
    )
    op.create_table(
        "gastos_fijos",
        sa.Column("descripcion", sa.String(length=150), nullable=False),
        sa.Column("categoria_id", sa.Uuid(), nullable=False),
        sa.Column("beneficiario", sa.String(length=120), nullable=True),
        sa.Column("valor", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("dia_del_mes", sa.Integer(), nullable=False),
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
        sa.CheckConstraint("dia_del_mes BETWEEN 1 AND 28", name=op.f("ck_gastos_fijos_dia_valido")),
        sa.CheckConstraint("valor > 0", name=op.f("ck_gastos_fijos_valor_positivo")),
        sa.ForeignKeyConstraint(
            ["categoria_id"],
            ["categorias_gasto.id"],
            name=op.f("fk_gastos_fijos_categoria_id_categorias_gasto"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gastos_fijos")),
    )
    op.create_table(
        "presupuestos_gasto",
        sa.Column("categoria_id", sa.Uuid(), nullable=False),
        sa.Column("mes", sa.Date(), nullable=False),
        sa.Column("valor", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "extract(day from mes) = 1", name=op.f("ck_presupuestos_gasto_primer_dia_del_mes")
        ),
        sa.CheckConstraint("valor >= 0", name=op.f("ck_presupuestos_gasto_valor_no_negativo")),
        sa.ForeignKeyConstraint(
            ["categoria_id"],
            ["categorias_gasto.id"],
            name=op.f("fk_presupuestos_gasto_categoria_id_categorias_gasto"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_presupuestos_gasto")),
        sa.UniqueConstraint("categoria_id", "mes", name=op.f("uq_presupuestos_gasto_categoria_id")),
    )
    op.create_table(
        "gastos",
        sa.Column("numero", sa.String(length=20), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("categoria_id", sa.Uuid(), nullable=False),
        sa.Column("sede_id", sa.Uuid(), nullable=False),
        sa.Column("descripcion", sa.String(length=200), nullable=False),
        sa.Column("beneficiario", sa.String(length=120), nullable=True),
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
        sa.Column("gasto_fijo_id", sa.Uuid(), nullable=True),
        sa.Column(
            "estado",
            sa.Enum(
                "REGISTRADO",
                "ANULADO",
                name="estado_gasto",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("anulado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("anulado_por", sa.Uuid(), nullable=True),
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
        sa.CheckConstraint("valor > 0", name=op.f("ck_gastos_valor_positivo")),
        sa.ForeignKeyConstraint(
            ["categoria_id"],
            ["categorias_gasto.id"],
            name=op.f("fk_gastos_categoria_id_categorias_gasto"),
        ),
        sa.ForeignKeyConstraint(
            ["gasto_fijo_id"],
            ["gastos_fijos.id"],
            name=op.f("fk_gastos_gasto_fijo_id_gastos_fijos"),
        ),
        sa.ForeignKeyConstraint(["sede_id"], ["sedes.id"], name=op.f("fk_gastos_sede_id_sedes")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gastos")),
        sa.UniqueConstraint("numero", name=op.f("uq_gastos_numero")),
    )
    op.create_index(op.f("ix_gastos_categoria_id"), "gastos", ["categoria_id"], unique=False)
    op.create_index("ix_gastos_fecha", "gastos", ["fecha"], unique=False)

    for nombre, grupo in CATEGORIAS:
        op.execute(
            sa.text(
                "INSERT INTO categorias_gasto (id, nombre, grupo, activo) "
                "VALUES (gen_random_uuid(), :n, :g, true) ON CONFLICT (nombre) DO NOTHING"
            ).bindparams(n=nombre, g=grupo)
        )
    op.execute(
        "INSERT INTO secuencias (id, codigo, prefijo, siguiente) VALUES "
        "(gen_random_uuid(), 'GASTO', 'GTO', 1) ON CONFLICT (codigo) DO NOTHING"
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


def downgrade() -> None:
    for codigo in PERMISOS:
        op.execute(
            sa.text(
                "DELETE FROM roles_permisos WHERE permiso_id IN "
                "(SELECT id FROM permisos WHERE codigo = :c)"
            ).bindparams(c=codigo)
        )
        op.execute(sa.text("DELETE FROM permisos WHERE codigo = :c").bindparams(c=codigo))
    op.execute("DELETE FROM secuencias WHERE codigo = 'GASTO'")
    op.drop_index("ix_gastos_fecha", table_name="gastos")
    op.drop_index(op.f("ix_gastos_categoria_id"), table_name="gastos")
    op.drop_table("gastos")
    op.drop_table("presupuestos_gasto")
    op.drop_table("gastos_fijos")
    op.drop_table("categorias_gasto")
