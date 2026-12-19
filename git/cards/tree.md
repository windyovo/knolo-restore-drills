# Why does the revision marker remain literal?

With export-subst assigned to REVISION, git archive of the fixed commit expanded $Format:%H$ to the full commit ID. Archiving HEAD^{tree} from the same commit preserved the literal text. The tree supplied no commit context for the substitution, and the ZIP comment was empty. Archive the commit and compare both fields with an independently recorded release ID. On an unfamiliar artifact also check whether export-subst was set on that file. A blank comment alone cannot identify the command. Compare fixed and tree in evidence/measured.json.
