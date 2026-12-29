from alembic import context

from backend.db import database

with database(True).connect() as conn:
    context.configure(connection=conn)
    with context.begin_transaction():
        context.run_migrations()
