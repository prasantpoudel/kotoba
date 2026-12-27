from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    op.execute("""
        ALTER TABLE decks
        ADD COLUMN image_key TEXT CHECK (image_key ~ '^[a-f0-9]{64}$'),
        ADD COLUMN image_data TEXT
    """)
