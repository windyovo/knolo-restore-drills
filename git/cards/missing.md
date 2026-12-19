# Why is my tracked translation missing from the package?

The checkout rendered a ticket that read "Parcels: 3". Git listed labels/en.json in its index. Yet the broken ZIP lacked this required runtime file, despite a matching revision stamp and ZIP comment. In this example .gitattributes assigned export-ignore to that exact path. Remove that assignment, commit the change and inspect a fresh ZIP. Keep the independent list of required files outside the package. On an unknown ZIP, absence alone cannot establish which rule caused it. Compare broken and fixed in evidence/measured.json.
