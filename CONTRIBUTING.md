# Contributing

1. `pip install -e ".[dev]"` and `pytest -q` before opening a PR.
2. New features map to a pointer (P1–P10 or R1–R7). Update `skills/sarathi/references/pointers.md`
   and add a test.
3. Security issues: open a private advisory on GitHub, not a public issue.
4. Keep the core dependency-free beyond Pydantic. Provider SDKs go in optional extras.
