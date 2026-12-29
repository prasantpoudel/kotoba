BEGIN;
GRANT USAGE ON SCHEMA public TO kotoba_app, kotoba_backup;
GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON
    preferences, decks, words, meanings, tags, sources, examples,
    memberships, word_tags, word_sources, cards, states, sessions, events, example_flags
TO kotoba_app;
GRANT SELECT, UPDATE ON backup_configuration TO kotoba_app;
GRANT UPDATE (manual_started_at, manual_completed_at, manual_error, manual_archive)
    ON backup_configuration TO kotoba_backup;
GRANT SELECT, INSERT, TRUNCATE ON word_revisions, word_contributions, vocabulary_exports TO kotoba_app;
GRANT SELECT, INSERT, UPDATE, TRUNCATE ON import_batches TO kotoba_app;
GRANT SELECT ON effective TO kotoba_app;
GRANT USAGE, SELECT, UPDATE ON SEQUENCE events_seq_seq, word_revisions_seq_seq TO kotoba_app;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO kotoba_backup;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA public TO kotoba_backup;
COMMIT;
