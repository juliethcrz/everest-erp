"""«Recordarme»: la cookie de sesión sobrevive al cierre del navegador

Revisión: 2c7a9e5d1f36
Anterior: 9d3f2b6e8a14
Fecha: 2026-12-20 17:56:44.506196
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "2c7a9e5d1f36"
down_revision: str | None = "9d3f2b6e8a14"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "tokens_refresco",
        sa.Column("recordar", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("tokens_refresco", "recordar")
