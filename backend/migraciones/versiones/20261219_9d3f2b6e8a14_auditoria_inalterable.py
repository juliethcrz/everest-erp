"""auditoría inalterable e índice para el límite por dirección

Revisión: 9d3f2b6e8a14
Anterior: 4b9e0c3a7d21
Fecha: 2026-12-19 10:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "9d3f2b6e8a14"
down_revision: str | None = "4b9e0c3a7d21"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index("ix_auditoria_ip_creado_en", "auditoria", ["ip", "creado_en"])

    # Quien llegue a la base (un error, un script, alguien con acceso) no puede tapar lo
    # que pasó: la auditoría solo acepta registros nuevos (RNF-12)
    op.execute(
        """
        CREATE FUNCTION auditoria_solo_agregar() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'La auditoría no se puede modificar, borrar ni vaciar';
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        "CREATE TRIGGER auditoria_inmutable BEFORE UPDATE OR DELETE "
        "ON auditoria FOR EACH ROW EXECUTE FUNCTION auditoria_solo_agregar()"
    )
    # TRUNCATE no pasa por los triggers de fila: necesita el suyo
    for tabla, funcion in (
        ("auditoria", "auditoria_solo_agregar"),
        ("reportes_generados", "reportes_generados_solo_agregar"),
    ):
        op.execute(
            f"CREATE TRIGGER {tabla}_sin_vaciar BEFORE TRUNCATE "
            f"ON {tabla} FOR EACH STATEMENT EXECUTE FUNCTION {funcion}()"
        )


def downgrade() -> None:
    op.execute("DROP TRIGGER reportes_generados_sin_vaciar ON reportes_generados")
    op.execute("DROP TRIGGER auditoria_sin_vaciar ON auditoria")
    op.execute("DROP TRIGGER auditoria_inmutable ON auditoria")
    op.execute("DROP FUNCTION auditoria_solo_agregar()")
    op.drop_index("ix_auditoria_ip_creado_en", table_name="auditoria")
