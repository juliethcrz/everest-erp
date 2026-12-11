"""territorio DANE celular y notas de terceros

Revisión: 6b7681ac4d30
Anterior: 3bcaaa6d10fc
Fecha: 2026-12-11 22:11:32.237377
"""

import unicodedata
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from everest_api.modulos.territorio import catalogo

revision: str = "6b7681ac4d30"
down_revision: str | None = "3bcaaa6d10fc"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _normalizar(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if c.isalnum())


def _celular(telefono: str | None) -> str | None:
    digitos = "".join(c for c in telefono or "" if c.isdigit())
    if len(digitos) == 12 and digitos.startswith("57"):
        digitos = digitos[2:]
    return digitos if len(digitos) == 10 and digitos.startswith("3") else None


def _migrar_datos() -> None:
    """Pasa los datos de texto libre a los campos estructurados, sin perder nada.

    La ciudad se busca en el catálogo DANE por nombre; si no hay una coincidencia única,
    queda como nota para que alguien elija el municipio. Igual con teléfonos que no son
    un celular colombiano.
    """
    conexion = op.get_bind()
    por_nombre: dict[str, list[str]] = {}
    for codigo, nombre in conexion.execute(sa.text("SELECT codigo, nombre FROM municipios")):
        por_nombre.setdefault(_normalizar(nombre), []).append(codigo)
    por_nombre[_normalizar("Bogotá")] = ["11001"]

    terceros = conexion.execute(sa.text("SELECT id, telefono, ciudad, notas FROM terceros")).all()
    for tercero_id, telefono, ciudad, notas in terceros:
        celular = _celular(telefono)
        # «San Victorino, Bogotá» → se prueba cada parte, de la última a la primera
        partes = [ciudad, *reversed((ciudad or "").split(","))] if ciudad else []
        candidatos = next(
            (por_nombre[clave] for parte in partes if (clave := _normalizar(parte)) in por_nombre),
            [],
        )
        municipio = candidatos[0] if len(candidatos) == 1 else None
        conexion.execute(
            sa.text("UPDATE terceros SET celular = :c, municipio_codigo = :m WHERE id = :id"),
            {"c": celular, "m": municipio, "id": tercero_id},
        )
        pendientes = [notas] if notas else []
        if telefono and celular is None:
            pendientes.append(f"Teléfono registrado antes: {telefono}")
        if ciudad and municipio is None:
            pendientes.append(f"Ciudad registrada antes: {ciudad}. Falta elegir el municipio")
        for texto in pendientes:
            conexion.execute(
                sa.text(
                    "INSERT INTO notas_tercero (id, tercero_id, texto, autor_nombre) "
                    "VALUES (gen_random_uuid(), :t, :x, 'Migración de datos')"
                ),
                {"t": tercero_id, "x": texto},
            )


def upgrade() -> None:
    op.create_table(
        "departamentos",
        sa.Column("codigo", sa.String(length=2), nullable=False),
        sa.Column("nombre", sa.String(length=80), nullable=False),
        sa.PrimaryKeyConstraint("codigo", name=op.f("pk_departamentos")),
    )
    op.create_table(
        "municipios",
        sa.Column("codigo", sa.String(length=5), nullable=False),
        sa.Column("nombre", sa.String(length=80), nullable=False),
        sa.Column("departamento_codigo", sa.String(length=2), nullable=False),
        sa.Column("latitud", sa.Numeric(precision=8, scale=5), nullable=False),
        sa.Column("longitud", sa.Numeric(precision=8, scale=5), nullable=False),
        sa.ForeignKeyConstraint(
            ["departamento_codigo"],
            ["departamentos.codigo"],
            name=op.f("fk_municipios_departamento_codigo_departamentos"),
        ),
        sa.PrimaryKeyConstraint("codigo", name=op.f("pk_municipios")),
    )
    op.create_index(
        op.f("ix_municipios_departamento_codigo"),
        "municipios",
        ["departamento_codigo"],
        unique=False,
    )
    op.create_index(op.f("ix_municipios_nombre"), "municipios", ["nombre"], unique=False)
    op.create_table(
        "notas_tercero",
        sa.Column("tercero_id", sa.Uuid(), nullable=False),
        sa.Column("texto", sa.String(length=1000), nullable=False),
        sa.Column("autor_id", sa.Uuid(), nullable=True),
        sa.Column("autor_nombre", sa.String(length=120), nullable=False),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["autor_id"], ["usuarios.id"], name=op.f("fk_notas_tercero_autor_id_usuarios")
        ),
        sa.ForeignKeyConstraint(
            ["tercero_id"],
            ["terceros.id"],
            name=op.f("fk_notas_tercero_tercero_id_terceros"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notas_tercero")),
    )
    op.create_index(
        "ix_notas_tercero_fecha", "notas_tercero", ["tercero_id", "creado_en"], unique=False
    )
    op.add_column("terceros", sa.Column("celular", sa.String(length=10), nullable=True))
    op.add_column("terceros", sa.Column("municipio_codigo", sa.String(length=5), nullable=True))
    op.create_index(op.f("ix_terceros_celular"), "terceros", ["celular"], unique=False)
    op.create_index(
        op.f("ix_terceros_municipio_codigo"), "terceros", ["municipio_codigo"], unique=False
    )
    op.bulk_insert(
        sa.table("departamentos", sa.column("codigo"), sa.column("nombre")),
        catalogo.departamentos(),
    )
    op.bulk_insert(
        sa.table(
            "municipios",
            sa.column("codigo"),
            sa.column("nombre"),
            sa.column("departamento_codigo"),
            sa.column("latitud", sa.Numeric),
            sa.column("longitud", sa.Numeric),
        ),
        catalogo.municipios(),
    )
    op.create_foreign_key(
        op.f("fk_terceros_municipio_codigo_municipios"),
        "terceros",
        "municipios",
        ["municipio_codigo"],
        ["codigo"],
    )
    _migrar_datos()
    op.drop_column("terceros", "ciudad")
    op.drop_column("terceros", "notas")
    op.drop_column("terceros", "telefono")
    op.add_column(
        "usuarios",
        sa.Column("debe_cambiar_contrasena", sa.Boolean(), server_default="false", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("usuarios", "debe_cambiar_contrasena")
    op.add_column(
        "terceros", sa.Column("telefono", sa.VARCHAR(length=30), autoincrement=False, nullable=True)
    )
    op.add_column(
        "terceros", sa.Column("notas", sa.VARCHAR(length=1000), autoincrement=False, nullable=True)
    )
    op.add_column(
        "terceros", sa.Column("ciudad", sa.VARCHAR(length=80), autoincrement=False, nullable=True)
    )
    # De vuelta a texto libre: el celular al teléfono, el municipio a la ciudad y las
    # notas unidas en un solo campo
    op.execute(
        "UPDATE terceros t SET telefono = t.celular, ciudad = m.nombre "
        "FROM municipios m WHERE m.codigo = t.municipio_codigo"
    )
    op.execute("UPDATE terceros SET telefono = celular WHERE municipio_codigo IS NULL")
    op.execute(
        "UPDATE terceros t SET notas = left(n.textos, 1000) FROM ("
        "  SELECT tercero_id, string_agg(texto, ' / ' ORDER BY creado_en) AS textos"
        "  FROM notas_tercero GROUP BY tercero_id"
        ") n WHERE n.tercero_id = t.id"
    )
    op.drop_constraint(
        op.f("fk_terceros_municipio_codigo_municipios"), "terceros", type_="foreignkey"
    )
    op.drop_index(op.f("ix_terceros_municipio_codigo"), table_name="terceros")
    op.drop_index(op.f("ix_terceros_celular"), table_name="terceros")
    op.drop_column("terceros", "municipio_codigo")
    op.drop_column("terceros", "celular")
    op.drop_index("ix_notas_tercero_fecha", table_name="notas_tercero")
    op.drop_table("notas_tercero")
    op.drop_index(op.f("ix_municipios_nombre"), table_name="municipios")
    op.drop_index(op.f("ix_municipios_departamento_codigo"), table_name="municipios")
    op.drop_table("municipios")
    op.drop_table("departamentos")
