# Use Fransys with a coding agent

> Offline copy. Read the official docs for your version at https://olejbondahl.github.io/fransys/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://olejbondahl.github.io/fransys/X.Y.Z/llms.txt. Use this copy only offline.

The official Fransys documentation is the site, one version per release. Paste this block into
your project's `CLAUDE.md` or `AGENTS.md` so every agent that works on the project finds it:

```markdown
## Fransys documentation
- Docs: https://olejbondahl.github.io/fransys/X.Y.Z/llms.txt, X.Y.Z from `importlib.metadata.version("fransys")` (floating pin: https://olejbondahl.github.io/fransys/latest/llms.txt). Read a page's `.md` URL, not its HTML.
- Look a public name or a finding code up with `python -m fransys help KEY`: it prints the signature, the docstring and the guide page.
- Write `import fransys as fr`; import only `fransys`. Write with the calls the guide index names under "Which call first".
- Offline only: the installed guide is `importlib.resources.files("fransys").joinpath("guide")`; start at `index.md`.
```

The part-file format is in
[the part-file contract](https://olejbondahl.github.io/fransys/X.Y.Z/contracts/part-file/index.md), at the same version path.
For type checking a design script, read [Type checking](keywords.md#type-checking).
