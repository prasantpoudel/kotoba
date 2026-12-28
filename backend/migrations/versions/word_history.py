from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    op.execute("""
        CREATE TABLE import_batches (
            id UUID PRIMARY KEY DEFAULT GEN_RANDOM_UUID(),
            source TEXT NOT NULL,
            filename TEXT,
            mode TEXT NOT NULL,
            summary JSONB,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );

        CREATE TABLE word_revisions (
            id UUID PRIMARY KEY DEFAULT GEN_RANDOM_UUID(),
            seq BIGINT GENERATED ALWAYS AS IDENTITY UNIQUE,
            word_id UUID NOT NULL REFERENCES words,
            batch_id UUID REFERENCES import_batches,
            origin TEXT NOT NULL,
            row_number INT,
            prior JSONB NOT NULL,
            result JSONB NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );

        CREATE INDEX word_history ON word_revisions (word_id, seq);

        CREATE TABLE word_contributions (
            id UUID PRIMARY KEY DEFAULT GEN_RANDOM_UUID(),
            revision_id UUID NOT NULL REFERENCES word_revisions,
            position INT NOT NULL,
            change JSONB NOT NULL,
            UNIQUE (revision_id, position)
        )
    """)
