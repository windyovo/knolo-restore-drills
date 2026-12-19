# Can a release omit optional test fixtures?

For this ticket renderer the sample input belongs to the checkout test suite. The release contract requires ticket.txt and labels/en.json, and permits tests/sample.json to be absent. The committed tests/ export-ignore rule suppresses this sample in all five runs. The fixed ZIP passes even with that omission. Decide which files a consumer needs before looking at the archive. Keep development inputs on a separate optional list. See contract.json and the fixed result in evidence/measured.json.
