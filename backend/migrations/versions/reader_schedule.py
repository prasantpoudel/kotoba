from alembic import op

revision = "011"
down_revision = "010"


def upgrade():
    op.execute("""
        ALTER TABLE words
        ADD COLUMN reader_due TIMESTAMPTZ,
        ADD COLUMN reader_known BOOLEAN NOT NULL DEFAULT FALSE;

        CREATE INDEX reader_due_words ON words (reader_due)
        WHERE reader_due IS NOT NULL
    """)
