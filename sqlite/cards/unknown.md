# When to pause an inconclusive restore

UNKNOWN means the comparison lacks usable evidence. Examples include a missing revision, an absent witness field, duplicate stock keys, or an empty integrity result. Recover the complete records from the independent observer and the reopened database. Never treat a missing count as zero.

AHEAD means the copy has a later revision than the requested one. A newer copy may include changes the operator meant to exclude. Confirm the target before proceeding.

DAMAGED means the supplied SQLite integrity report contains a diagnostic instead of the single expected ok result. Keep the evidence, isolate the candidate and repeat the check on a separate restored copy. The JSON checker cannot validate how the supplied report was collected.
