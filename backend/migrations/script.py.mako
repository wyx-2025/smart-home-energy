"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
Create Date: ${create_date}

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
import sqlmodel  # noqa: F401  autogenerate 產生的欄位型別會用到
${imports if imports else ""}

# revision identifiers, used by Alembic.
revision: str = ${repr(up_revision)}
down_revision: str | Sequence[str] | None = ${repr(down_revision)}
branch_labels: str | Sequence[str] | None = ${repr(branch_labels)}
depends_on: str | Sequence[str] | None = ${repr(depends_on)}


def upgrade() -> None:
    """升級：套用這個版本的結構變更。"""
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    """降級：撤銷這個版本的結構變更。"""
    ${downgrades if downgrades else "pass"}
