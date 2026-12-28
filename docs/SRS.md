# Scheduling
Disable fuzz. Bind previews to a server instant and version. Prioritize learning then reviews ordered by due time then unseen cards. Count distinct introduced words per local study day. Undo appends a reversal and advances version. Accuracy is non-Again responses divided by effective ratings. Separate reviews from learning, and mature reviews by prior stability of at least 21 days.

## Review contract
The queue returns relative intervals in seconds for all four ratings. Submission recomputes from the locked snapshot at the server's current UTC instant. Fuzz is off. The commit rejects a changed interval, preference checksum, day, queue head or version. A retry with the same UUID returns the saved result. Due timestamps are relative to submission, so time spent thinking does not shorten the step.

States use zero for unseen and FSRS values 1, 2 and 3 for learning, review and relearning. State JSON preserves the complete library card, including step, last review, stability and difficulty. Repetitions count ratings. Lapses count Again from review. The first rating across a word's cards consumes one new-word slot. Reviews consume a slot when their prior state is review. Learning repetitions remain eligible. A deck session additionally applies that deck's limits. Global study applies global limits. Membership changes affect historical deck attribution.

Decks are included in SRS by default. Pausing a deck excludes cards whose vocabulary belongs only to paused decks from global and deck-specific queues, while retaining cards and review state. A word shared with any enabled deck remains eligible. Vocabulary without a deck remains eligible in global study. A paused deck cannot start a deck-specific session.

## Statistics
Heatmap and accuracy use effective ratings after reversals. Learning includes first exposures and relearning. Study time sums reported response durations. Streaks use consecutive local study days with at least one effective rating, allowing today to be unfinished. State counts cover enabled, active cards. Forecast groups their existing due timestamps by study day, rolls overdue work into today and excludes unseen cards. It cannot predict future ratings. The dashboard estimate assumes 12 seconds per available card. Progress compares today's ratings with work currently available.
