BEGIN;
GRANT USAGE ON SCHEMA public TO kotoba_app, kotoba_backup;
GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON
    preferences, decks, words, meanings, tags, sources, examples,
    memberships, word_tags, word_sources, cards, states, sessions, events
TO kotoba_app;
GRANT SELECT ON effective TO kotoba_app;
GRANT USAGE, SELECT, UPDATE ON SEQUENCE events_seq_seq TO kotoba_app;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO kotoba_backup;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA public TO kotoba_backup;
COMMIT;
