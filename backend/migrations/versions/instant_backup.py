from alembic import op

revision = "006"
down_revision = "005"


def upgrade():
    op.execute("""
        ALTER TABLE backup_configuration
        ADD COLUMN manual_requested_at TIMESTAMPTZ,
        ADD COLUMN manual_started_at TIMESTAMPTZ,
        ADD COLUMN manual_completed_at TIMESTAMPTZ,
        ADD COLUMN manual_error TEXT,
        ADD COLUMN manual_archive TEXT;
    """)
