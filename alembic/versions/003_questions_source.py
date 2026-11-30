"""Add a source column to questions

Holds the URL a question's answer was checked against. Filled from the sheet's
"Source" column by scripts/sheets_sync/Code.gs. Kept separate from "The Link",
which is the chain connection between questions.

`if not exists` so the migration is safe on a database where the column was
already added by hand ahead of a deploy.

Revision ID: 003
Revises: 002
Create Date: 2026-11-30 00:00:00.000000

"""
from alembic import op

revision = '003'
down_revision = '002'
branch_labels = None
depends_on = None


def upgrade():
    op.execute("alter table public.questions add column if not exists source text")


def downgrade():
    op.execute("alter table public.questions drop column if exists source")
