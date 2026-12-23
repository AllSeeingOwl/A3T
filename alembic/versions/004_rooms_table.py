"""Add rooms table

Holds phones-and-TV games in progress, so a server restart doesn't end them.
Rows are deleted once they are 24 hours old (src/rooms/store.py).

Revision ID: 004
Revises: 003
Create Date: 2026-12-22 00:00:00.000000

"""
from alembic import op

revision = '004'
down_revision = '003'
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        create table public.rooms (
            code        varchar(8) primary key,
            created_at  double precision not null,
            state       json not null
        )
    """)
    op.execute("create index ix_rooms_created_at on public.rooms (created_at)")
    # No policies: rooms hold the host's and players' keys, so only the backend can read them.
    op.execute("alter table public.rooms enable row level security")


def downgrade():
    op.execute("drop table if exists public.rooms")
