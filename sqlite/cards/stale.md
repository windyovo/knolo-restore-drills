# Why a healthy backup kept old inventory

STALE means the copy belongs to the intended source but carries an earlier revision. In this drill an explicit read transaction first saw revision 41. A writer committed revision 42 before the backup call. The existing WAL reader still saw 41, so its backup reopened with three bolts instead of seven. SQLite reported ok on the structural check.

Record which connection started the backup. Preserve the old copy for diagnosis. If those reads are still needed, use a separate connection for the new attempt. If you own the read transaction and it has served its purpose, end it and retry. Never roll back someone else's transaction. Reopen the new copy and compare against the target captured outside the backup.
