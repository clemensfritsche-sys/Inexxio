"""Alle Mails an einem Ort: wo eine Mail liegt, wer sie sieht, und was über einen Absender entschieden ist.

* ``message_copies``: eine Mail, mehrere Postfächer. Ersetzt ``messages.gmail_id``, ``thread_id`` und ``read_marked``
  (Zwei-Deploy-Regel: die Spalten bleiben bis zum Folge-Deploy stehen).
* ``messages.personal``: nur diese Personen sehen sie; leer = das Haus. ``to_house``: stand das Haus im «An»?
* ``mail_senders``: «Künftig immer ins ERP» und «Nie ins ERP», je Postfach und Adresse.

Revision ID: 274
Revises: 273
"""

from alembic import op

revision = "274"
down_revision = "273"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE message_copies (
        id BIGSERIAL PRIMARY KEY,
        message_id bigint NOT NULL REFERENCES messages (id),
        channel varchar(20) NOT NULL,
        gmail_id varchar(64) NOT NULL,
        thread_id varchar(64),
        read_marked boolean NOT NULL DEFAULT false,
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE UNIQUE INDEX uq_message_copies_gmail ON message_copies (channel, gmail_id)")
    op.execute("CREATE INDEX ix_message_copies_message_id ON message_copies (message_id)")
    op.execute("CREATE INDEX ix_message_copies_thread ON message_copies (channel, thread_id)")
    op.execute("""
    INSERT INTO message_copies (message_id, channel, gmail_id, thread_id, read_marked, created_at, updated_at)
    SELECT id, channel, gmail_id, thread_id, read_marked, created_at, created_at
      FROM messages WHERE gmail_id IS NOT NULL""")
    op.execute("ALTER TABLE messages ADD COLUMN personal bigint[], "
               "ADD COLUMN to_house boolean NOT NULL DEFAULT true")
    op.execute("""
    CREATE TABLE mail_senders (
        id BIGSERIAL PRIMARY KEY,
        channel varchar(20) NOT NULL,
        address varchar(255) NOT NULL,
        keep boolean NOT NULL,
        decided_by bigint NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE UNIQUE INDEX uq_mail_senders ON mail_senders (channel, address)")


def downgrade() -> None:
    op.execute("DROP TABLE mail_senders")
    op.execute("ALTER TABLE messages DROP COLUMN personal, DROP COLUMN to_house")
    op.execute("DROP TABLE message_copies")
