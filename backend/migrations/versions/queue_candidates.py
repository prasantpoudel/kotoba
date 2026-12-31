from alembic import op

revision = "010"
down_revision = "009"


def upgrade():
    op.execute("""
        CREATE INDEX introduced_cards ON states (card_id)
        WHERE state <> 0;

        CREATE INDEX future_cards ON states (due_at, card_id);

        CREATE INDEX buried_cards ON cards (buried_until, id)
        WHERE buried_until IS NOT NULL
    """)
