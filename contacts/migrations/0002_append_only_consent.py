from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("contacts", "0001_initial")]

    operations = [
        migrations.RunSQL(
            """
            CREATE FUNCTION contacts_reject_consent_change() RETURNS trigger
            LANGUAGE plpgsql AS $$
            BEGIN
                RAISE EXCEPTION 'Consent history is append-only';
            END;
            $$;
            CREATE TRIGGER immutable_consent
            BEFORE UPDATE OR DELETE ON contacts_consentrecord
            FOR EACH ROW EXECUTE FUNCTION contacts_reject_consent_change();
            """,
            reverse_sql="""
            DROP TRIGGER immutable_consent ON contacts_consentrecord;
            DROP FUNCTION contacts_reject_consent_change();
            """,
        )
    ]
