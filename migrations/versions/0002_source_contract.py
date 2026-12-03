"""Associe chaque nouvelle capture à la décision de qualification utilisée."""
from alembic import op

revision = "0002_contrat"
down_revision = "0001_collecte"


def upgrade():
    op.execute("""
        CREATE TABLE source_contract (
            sha256 text PRIMARY KEY, source_id text NOT NULL REFERENCES source,
            registry_entry jsonb NOT NULL
        );
        ALTER TABLE raw_snapshot ADD COLUMN contract_sha256 text REFERENCES source_contract;
    """)


def downgrade():
    raise RuntimeError("Conserver la provenance des captures archivées.")
