# What to look for when reviewing this repository

Must be fixed before merging:

- A new tool with no strict argument model or no `risk=`.
- An irreversible action that can run without an approver, or a default that allows it.
- A run, check or reply that did not finish but is reported as finished.
- Text from a tool, file, page or error that reaches the model unmarked when its source is untrusted.
- Model or trace text that reaches the live view's page or the terminal without escaping.
- A change to an existing test that makes it check less.
- A private path, name, prompt or key in code, tests, docs or pictures.

Worth saying: new logic with no test that fails without it; a claim in the docs that the code does not do.

Leave out: formatting, naming, and patterns the file already uses. Support for one vendor only is
fine when the text says so.
