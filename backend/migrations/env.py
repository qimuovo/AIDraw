from app.database import engine,meta
from alembic import context
with engine.connect() as conn:
    context.configure(connection=conn,target_metadata=meta,render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()
