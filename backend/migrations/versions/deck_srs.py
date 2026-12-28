from alembic import op

revision = "007"
down_revision = "006"


def upgrade():
    op.execute("""
        ALTER TABLE decks
        ADD COLUMN srs_enabled BOOLEAN NOT NULL DEFAULT TRUE
    """)
