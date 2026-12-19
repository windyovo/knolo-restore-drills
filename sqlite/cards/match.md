# Confirm the requested checkpoint after renewal

MATCH requires the expected source, revision and every stock row, plus an ok integrity check on the reopened copy. The witness is a separate observation of the committed target. Read its marker and inventory in one transaction and preserve them apart from the copies.

Both writer and renewed reached depot-A revision 42 with seven bolts and three nuts. The renewed case used the same connection as the stale case after ending its old read transaction. There were no later writes in this drill. On an active system another commit can arrive before the retry. Always compare again.

This decision covers the recorded stock projection at the requested checkpoint. It cannot establish the latest state now, the health of another table or the authenticity of the witness.
