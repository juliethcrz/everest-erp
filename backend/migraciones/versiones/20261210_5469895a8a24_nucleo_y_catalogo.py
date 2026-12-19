"""nucleo y catalogo

Revisión: 5469895a8a24
Anterior: ninguna (primera migración)
Fecha: 2026-12-10 18:17:24.771184
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "5469895a8a24"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "auditoria",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("entidad", sa.String(length=60), nullable=False),
        sa.Column("entidad_id", sa.String(length=40), nullable=False),
        sa.Column("accion", sa.String(length=30), nullable=False),
        sa.Column("antes", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("despues", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("usuario_id", sa.Uuid(), nullable=True),
        sa.Column("usuario_correo", sa.String(length=120), nullable=True),
        sa.Column("ip", sa.String(length=45), nullable=True),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_auditoria")),
    )
    op.create_index(op.f("ix_auditoria_creado_en"), "auditoria", ["creado_en"], unique=False)
    op.create_table(
        "categorias",
        sa.Column("nombre", sa.String(length=80), nullable=False),
        sa.Column("prefijo", sa.String(length=5), nullable=False),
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
        sa.Column("activo", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_categorias")),
        sa.UniqueConstraint("nombre", name=op.f("uq_categorias_nombre")),
        sa.UniqueConstraint("prefijo", name=op.f("uq_categorias_prefijo")),
    )
    op.create_table(
        "empresa",
        sa.Column("nombre", sa.String(length=150), nullable=False),
        sa.Column("nit", sa.String(length=20), nullable=True),
        sa.Column("direccion", sa.String(length=200), nullable=True),
        sa.Column("ciudad", sa.String(length=80), nullable=True),
        sa.Column("telefono", sa.String(length=30), nullable=True),
        sa.Column("correo", sa.String(length=120), nullable=True),
        sa.Column("moneda", sa.String(length=3), nullable=False),
        sa.Column("zona_horaria", sa.String(length=40), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_empresa")),
    )
    op.create_table(
        "permisos",
        sa.Column("codigo", sa.String(length=60), nullable=False),
        sa.Column("descripcion", sa.String(length=200), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_permisos")),
        sa.UniqueConstraint("codigo", name=op.f("uq_permisos_codigo")),
    )
    op.create_table(
        "roles",
        sa.Column("nombre", sa.String(length=60), nullable=False),
        sa.Column("descripcion", sa.String(length=200), nullable=True),
        sa.Column("es_del_sistema", sa.Boolean(), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_roles")),
        sa.UniqueConstraint("nombre", name=op.f("uq_roles_nombre")),
    )
    op.create_table(
        "secuencias",
        sa.Column("codigo", sa.String(length=20), nullable=False),
        sa.Column("prefijo", sa.String(length=10), nullable=False),
        sa.Column("siguiente", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_secuencias")),
        sa.UniqueConstraint("codigo", name=op.f("uq_secuencias_codigo")),
    )
    op.create_table(
        "sedes",
        sa.Column("nombre", sa.String(length=80), nullable=False),
        sa.Column("ciudad", sa.String(length=80), nullable=False),
        sa.Column("direccion", sa.String(length=200), nullable=True),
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
        sa.Column("activo", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sedes")),
        sa.UniqueConstraint("nombre", name=op.f("uq_sedes_nombre")),
    )
    op.create_table(
        "productos",
        sa.Column("codigo", sa.String(length=20), nullable=False),
        sa.Column("nombre", sa.String(length=150), nullable=False),
        sa.Column("descripcion", sa.String(length=500), nullable=True),
        sa.Column("categoria_id", sa.Uuid(), nullable=False),
        sa.Column("marca", sa.String(length=60), nullable=True),
        sa.Column("iva_pct", sa.Numeric(precision=5, scale=2), nullable=False),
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
        sa.ForeignKeyConstraint(
            ["categoria_id"], ["categorias.id"], name=op.f("fk_productos_categoria_id_categorias")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_productos")),
        sa.UniqueConstraint("codigo", name=op.f("uq_productos_codigo")),
    )
    op.create_index(op.f("ix_productos_categoria_id"), "productos", ["categoria_id"], unique=False)
    op.create_index(op.f("ix_productos_nombre"), "productos", ["nombre"], unique=False)
    op.create_table(
        "roles_permisos",
        sa.Column("rol_id", sa.Uuid(), nullable=False),
        sa.Column("permiso_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["permiso_id"],
            ["permisos.id"],
            name=op.f("fk_roles_permisos_permiso_id_permisos"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["rol_id"],
            ["roles.id"],
            name=op.f("fk_roles_permisos_rol_id_roles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("rol_id", "permiso_id", name=op.f("pk_roles_permisos")),
    )
    op.create_table(
        "usuarios",
        sa.Column("correo", sa.String(length=120), nullable=False),
        sa.Column("hash_contrasena", sa.String(length=255), nullable=False),
        sa.Column("nombre", sa.String(length=120), nullable=False),
        sa.Column("sede_id", sa.Uuid(), nullable=True),
        sa.Column("version_token", sa.Integer(), nullable=False),
        sa.Column("intentos_fallidos", sa.Integer(), nullable=False),
        sa.Column("bloqueado_hasta", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ultimo_acceso", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["sede_id"], ["sedes.id"], name=op.f("fk_usuarios_sede_id_sedes")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_usuarios")),
        sa.UniqueConstraint("correo", name=op.f("uq_usuarios_correo")),
    )
    op.create_table(
        "tokens_refresco",
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("hash_token", sa.String(length=64), nullable=False),
        sa.Column("expira_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revocado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reemplazado_por", sa.Uuid(), nullable=True),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuarios.id"],
            name=op.f("fk_tokens_refresco_usuario_id_usuarios"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tokens_refresco")),
        sa.UniqueConstraint("hash_token", name=op.f("uq_tokens_refresco_hash_token")),
    )
    op.create_index(
        op.f("ix_tokens_refresco_usuario_id"), "tokens_refresco", ["usuario_id"], unique=False
    )
    op.create_table(
        "usuarios_roles",
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("rol_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["rol_id"],
            ["roles.id"],
            name=op.f("fk_usuarios_roles_rol_id_roles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuarios.id"],
            name=op.f("fk_usuarios_roles_usuario_id_usuarios"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("usuario_id", "rol_id", name=op.f("pk_usuarios_roles")),
    )
    op.create_table(
        "variantes",
        sa.Column("producto_id", sa.Uuid(), nullable=False),
        sa.Column("sku", sa.String(length=40), nullable=False),
        sa.Column("atributos", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("precio_venta", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("stock_minimo", sa.Integer(), nullable=False),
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
        sa.CheckConstraint("precio_venta >= 0", name=op.f("ck_variantes_precio_no_negativo")),
        sa.CheckConstraint("stock_minimo >= 0", name=op.f("ck_variantes_stock_minimo_no_negativo")),
        sa.ForeignKeyConstraint(
            ["producto_id"], ["productos.id"], name=op.f("fk_variantes_producto_id_productos")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_variantes")),
        sa.UniqueConstraint("sku", name=op.f("uq_variantes_sku")),
    )
    op.create_index(op.f("ix_variantes_producto_id"), "variantes", ["producto_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_variantes_producto_id"), table_name="variantes")
    op.drop_table("variantes")
    op.drop_table("usuarios_roles")
    op.drop_index(op.f("ix_tokens_refresco_usuario_id"), table_name="tokens_refresco")
    op.drop_table("tokens_refresco")
    op.drop_table("usuarios")
    op.drop_table("roles_permisos")
    op.drop_index(op.f("ix_productos_nombre"), table_name="productos")
    op.drop_index(op.f("ix_productos_categoria_id"), table_name="productos")
    op.drop_table("productos")
    op.drop_table("sedes")
    op.drop_table("secuencias")
    op.drop_table("roles")
    op.drop_table("permisos")
    op.drop_table("empresa")
    op.drop_table("categorias")
    op.drop_index(op.f("ix_auditoria_creado_en"), table_name="auditoria")
    op.drop_table("auditoria")
