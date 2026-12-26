# xl-archive

- `src/index.xl` is the facade. `src/tar` and `src/zip` are the formats, `src/extract.xl` the only code that writes
  files for an archive, `src/names.xl` the name rules, `src/disk` what std does not give.
- An archive is untrusted: a check or limit MUST NOT be removed for speed or compatibility.
- A claim in `docs/security.md` MUST name a test that shows it.
- Extraction tests MUST stay under `scratch()` of `test/unit/support.xl`.
- `test/run.sh` MUST pass before a push.
- Commits go to `main`, in the Conventional Commits form.
