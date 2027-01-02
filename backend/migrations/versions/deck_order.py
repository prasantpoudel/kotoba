from alembic import op

revision = "012"
down_revision = "011"


def upgrade():
    op.execute("""
        ALTER TABLE memberships
        ADD COLUMN study_position INTEGER CHECK (study_position > 0)
    """)
