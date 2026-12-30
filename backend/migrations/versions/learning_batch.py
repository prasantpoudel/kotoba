from alembic import op

revision = "009"
down_revision = "008"


def upgrade():
    op.execute("""
        ALTER TABLE sessions
        ADD COLUMN learning_batch JSONB
    """)
