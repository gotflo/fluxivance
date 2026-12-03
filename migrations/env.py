from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool


# libpq reçoit l'adresse et le fichier de mot de passe de l'environnement.
with create_engine("postgresql+psycopg://", poolclass=NullPool).connect() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
