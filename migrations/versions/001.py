from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.execute("""
    CREATE TABLE flows (
        id uuid PRIMARY KEY,
        tenant text NOT NULL, actor text NOT NULL,
        brand text NOT NULL, store text NOT NULL,
        source text NOT NULL, review text NOT NULL,
        state jsonb NOT NULL, due timestamptz,
        created timestamptz NOT NULL DEFAULT now(),
        UNIQUE(tenant,brand,store,source,review)
    );
    CREATE INDEX pending ON flows(due) WHERE due IS NOT NULL;
    CREATE TABLE commands (
        tenant text, actor text, path text, key text,
        digest text NOT NULL, flow uuid REFERENCES flows(id),
        PRIMARY KEY(tenant,actor,path,key)
    )
    """)


def downgrade():
    op.drop_table("commands")
    op.drop_table("flows")
