from alembic import op

revision = "005"
down_revision = "004"


def upgrade():
    op.execute("""
        CREATE TABLE backup_configuration (
            id SMALLINT PRIMARY KEY CHECK (id = 1),
            bucket TEXT NOT NULL DEFAULT '',
            region TEXT NOT NULL DEFAULT 'ap-northeast-1',
            object_prefix TEXT NOT NULL DEFAULT 'kotoba',
            endpoint_url TEXT NOT NULL DEFAULT '',
            interval_days INT NOT NULL DEFAULT 2 CHECK (interval_days BETWEEN 1 AND 365),
            credentials_ciphertext TEXT,
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );

        INSERT INTO backup_configuration (id) VALUES (1);
    """)
