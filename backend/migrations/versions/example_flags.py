from alembic import op

revision = "008"
down_revision = "007"


def upgrade():
    # Keep a snapshot because editing vocabulary replaces its examples.
    op.execute("""
        CREATE TABLE example_flags (
            id UUID PRIMARY KEY DEFAULT GEN_RANDOM_UUID(),
            example_id UUID NOT NULL,
            selection TEXT NOT NULL,
            source_word TEXT NOT NULL,
            japanese TEXT NOT NULL,
            reading TEXT,
            english TEXT,
            deck TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX example_flags_unique ON example_flags (example_id, selection, COALESCE(deck, ''))
    """)
