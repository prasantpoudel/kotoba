from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.execute("""
        CREATE EXTENSION IF NOT EXISTS pg_trgm;

        CREATE TABLE preferences (id UUID PRIMARY KEY DEFAULT GEN_RANDOM_UUID(), data JSONB NOT NULL);

        INSERT INTO preferences (data)
        VALUES ('{}');

        CREATE TABLE decks (
            id UUID PRIMARY KEY DEFAULT GEN_RANDOM_UUID(),
            name TEXT UNIQUE NOT NULL,
            description TEXT DEFAULT '',
            color TEXT DEFAULT '#697d70',
            daily_new_limit INT CHECK (daily_new_limit >= 0),
            daily_review_limit INT CHECK (daily_review_limit >= 0),
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        );

        CREATE TABLE words (
            id UUID PRIMARY KEY DEFAULT GEN_RANDOM_UUID(),
            word TEXT NOT NULL,
            reading TEXT NOT NULL,
            normalized_word TEXT NOT NULL,
            normalized_reading TEXT NOT NULL,
            part_of_speech TEXT,
            jlpt_level TEXT,
            notes TEXT,
            deleted BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        );

        CREATE INDEX identity_idx ON words (normalized_word, normalized_reading);

        CREATE INDEX spelling ON words USING gin (normalized_word gin_trgm_ops);

        CREATE INDEX kana ON words USING gin (normalized_reading gin_trgm_ops);

        CREATE TABLE meanings (
            id UUID PRIMARY KEY DEFAULT GEN_RANDOM_UUID(),
            word_id UUID REFERENCES words,
            definition TEXT NOT NULL,
            language TEXT DEFAULT 'en',
            display_order INT
        );

        CREATE INDEX gloss ON meanings USING gin (LOWER(definition) gin_trgm_ops);

        CREATE INDEX meanings_word ON meanings (word_id);

        CREATE TABLE tags (id UUID PRIMARY KEY DEFAULT GEN_RANDOM_UUID(), name TEXT UNIQUE NOT NULL);

        CREATE TABLE sources (
            id UUID PRIMARY KEY DEFAULT GEN_RANDOM_UUID(),
            title TEXT UNIQUE NOT NULL,
            url TEXT,
            source_type TEXT,
            metadata JSONB,
            created_at TIMESTAMPTZ DEFAULT NOW()
        );

        CREATE TABLE examples (
            id UUID PRIMARY KEY DEFAULT GEN_RANDOM_UUID(),
            word_id UUID REFERENCES words,
            japanese TEXT,
            english TEXT,
            reading TEXT,
            source_id UUID REFERENCES sources,
            created_at TIMESTAMPTZ DEFAULT NOW()
        );

        CREATE INDEX example_word ON examples (word_id);

        CREATE TABLE memberships (
            word_id UUID REFERENCES words,
            deck_id UUID REFERENCES decks ON DELETE CASCADE,
            PRIMARY KEY (word_id, deck_id)
        );

        CREATE INDEX deck_words ON memberships (deck_id, word_id);

        CREATE TABLE word_tags (
            word_id UUID REFERENCES words,
            tag_id UUID REFERENCES tags,
            PRIMARY KEY (word_id, tag_id)
        );

        CREATE TABLE word_sources (
            word_id UUID REFERENCES words,
            source_id UUID REFERENCES sources,
            frequency INT,
            context TEXT,
            PRIMARY KEY (word_id, source_id)
        );

        CREATE TABLE cards (
            id UUID PRIMARY KEY DEFAULT GEN_RANDOM_UUID(),
            word_id UUID NOT NULL REFERENCES words,
            kind TEXT CHECK (kind IN ('Recognition', 'Reading', 'Production')),
            suspended BOOLEAN DEFAULT FALSE,
            buried_until TIMESTAMPTZ,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW(),
            UNIQUE (word_id, kind)
        );

        CREATE TABLE states (
            card_id UUID PRIMARY KEY REFERENCES cards,
            snapshot JSONB,
            state INT DEFAULT 0 CHECK (state BETWEEN 0 AND 3),
            due_at TIMESTAMPTZ DEFAULT NOW(),
            repetitions INT DEFAULT 0,
            lapses INT DEFAULT 0,
            version INT DEFAULT 0,
            scheduler_version TEXT
        );

        CREATE INDEX queue ON states (state, due_at, card_id);

        CREATE TABLE sessions (
            id UUID PRIMARY KEY DEFAULT GEN_RANDOM_UUID(),
            deck_id UUID REFERENCES decks ON DELETE SET NULL,
            started_at TIMESTAMPTZ DEFAULT NOW(),
            completed_at TIMESTAMPTZ,
            status TEXT DEFAULT 'active',
            session_type TEXT DEFAULT 'study'
        );

        CREATE TABLE events (
            id UUID PRIMARY KEY DEFAULT GEN_RANDOM_UUID(),
            seq BIGINT GENERATED ALWAYS AS IDENTITY UNIQUE,
            card_id UUID NOT NULL REFERENCES cards,
            session_id UUID REFERENCES sessions,
            rating INT CHECK (rating BETWEEN 1 AND 4),
            reviewed_at TIMESTAMPTZ NOT NULL,
            duration INT,
            prior JSONB,
            result JSONB,
            scheduler_version TEXT,
            idempotency_key UUID UNIQUE,
            reverses UUID UNIQUE REFERENCES events,
            CHECK ((rating IS NULL) = (reverses IS NOT NULL))
        );

        CREATE INDEX history ON events (reviewed_at);

        CREATE INDEX card_history ON events (card_id, seq);

        CREATE INDEX session_history ON events (session_id);

        CREATE VIEW effective AS
        SELECT
            e.*,
            c.word_id
        FROM events e
            JOIN cards c ON c.id = e.card_id
        WHERE e.rating IS NOT NULL
            AND NOT EXISTS (
                SELECT FROM events u
                WHERE u.reverses = e.id
            );
    """)
