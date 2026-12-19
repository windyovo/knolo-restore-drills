# Can identical commit identifiers ship different contents?

Yes. Both dirty and override identify the first commit in REVISION and in the ZIP comment. Only override used git archive --worktree-attributes. It picked up the edited local rules and shipped labels/en.json. A clean builder given just that commit would still omit the label. Record the archive options and commit the rule change before distributing a build others must reproduce. A matching identifier cannot establish the shipped file list or authenticate the bytes. Compare dirty and override in evidence/measured.json.
