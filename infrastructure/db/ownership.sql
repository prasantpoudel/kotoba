BEGIN;
REVOKE ALL ON DATABASE kotoba FROM PUBLIC;
GRANT CONNECT ON DATABASE kotoba TO kotoba_app, kotoba_backup;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

-- A template copy preserves object owners. Move only Kotoba relations.
DO $$
DECLARE
    relation TEXT;
BEGIN
    FOREACH relation IN ARRAY ARRAY[
        'alembic_version', 'preferences', 'decks', 'words', 'meanings', 'tags',
        'sources', 'examples', 'memberships', 'word_tags', 'word_sources',
        'cards', 'states', 'sessions', 'events', 'example_flags',
        'import_batches', 'word_revisions', 'word_contributions', 'vocabulary_exports',
        'backup_configuration'
    ] LOOP
        IF EXISTS (
            SELECT 1 FROM pg_tables
            WHERE schemaname = 'public' AND tablename = relation AND tableowner = 'postgres'
        ) THEN
            EXECUTE FORMAT('ALTER TABLE public.%I OWNER TO kotoba_migrator', relation);
        END IF;
    END LOOP;
    IF EXISTS (
        SELECT 1 FROM pg_views
        WHERE schemaname = 'public' AND viewname = 'effective' AND viewowner = 'postgres'
    ) THEN
        ALTER VIEW public.effective OWNER TO kotoba_migrator;
    END IF;
END $$;
COMMIT;
