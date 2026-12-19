# Why did my uncommitted fix leave the archive unchanged?

Here the edit was saved to disk but never committed. The dirty case removed the offending export-ignore line from the working copy of .gitattributes. A normal git archive of HEAD still used the committed rules, so labels/en.json was absent just as in broken. Look at git diff HEAD -- .gitattributes before repeating the build. Publish a corrected commit and retest from that revision. Compare the dirty and fixed observations in evidence/measured.json.
