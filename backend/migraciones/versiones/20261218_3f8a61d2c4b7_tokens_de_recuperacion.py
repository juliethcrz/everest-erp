"""tokens para recuperar la contraseña por correo (RF-007)

Revisión: 3f8a61d2c4b7
Anterior: e5b19d07a3c8
Fecha: 2026-12-18 02:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "3f8a61d2c4b7"
down_revision: str | None = "e5b19d07a3c8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tokens_recuperacion",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("hash_token", sa.String(length=64), nullable=False),
        sa.Column("expira_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("usado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ip", sa.String(length=45), nullable=True),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuarios.id"],
            name=op.f("fk_tokens_recuperacion_usuario_id_usuarios"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tokens_recuperacion")),
        sa.UniqueConstraint("hash_token", name=op.f("uq_tokens_recuperacion_hash_token")),
    )
    op.create_index(
        op.f("ix_tokens_recuperacion_usuario_id"), "tokens_recuperacion", ["usuario_id"]
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_tokens_recuperacion_usuario_id"), table_name="tokens_recuperacion")
    op.drop_table("tokens_recuperacion")
