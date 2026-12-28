from alembic import op

revision = "004"
down_revision = "003"


def upgrade():
    op.execute("""
        ALTER TABLE import_batches
        ADD COLUMN actor TEXT;

        ALTER TABLE word_revisions
        ADD COLUMN actor TEXT;

        CREATE INDEX revisions_by_batch ON word_revisions (batch_id, row_number);

        CREATE TABLE vocabulary_exports (
            id UUID PRIMARY KEY DEFAULT GEN_RANDOM_UUID(),
            actor TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            word_count INT NOT NULL
        )
    """)
