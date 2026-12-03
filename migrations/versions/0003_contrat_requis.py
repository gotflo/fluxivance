"""Exige un contrat vérifié sur chaque nouvelle capture."""
from alembic import op

revision = "0003_contrat_requis"
down_revision = "0002_contrat"


def upgrade():
    # Les captures antérieures à 0002 gardent leur attribution dans le JSON brut.
    op.execute("""
        ALTER TABLE raw_snapshot ADD CONSTRAINT raw_snapshot_contract_required
        CHECK (contract_sha256 IS NOT NULL) NOT VALID
    """)


def downgrade():
    op.drop_constraint("raw_snapshot_contract_required", "raw_snapshot", type_="check")
