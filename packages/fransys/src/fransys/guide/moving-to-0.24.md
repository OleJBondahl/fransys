# Moving to 0.24

> Offline copy. Read the official docs for your version at https://olejbondahl.github.io/fransys/X.Y.Z/ (X.Y.Z is `fransys.__version__`), or https://olejbondahl.github.io/fransys/X.Y.Z/llms.txt. Use this copy only offline.

This page lists what a 0.24 release changed that needs a change on your side. Read the BREAKING lines first.

## Unreleased

- BREAKING: the connection verbs move from the design to `fr`. `d.series`, `d.parallel`, `d.poles`, `d.mate`, `d.earth`, `d.pair` and `d.layout.order` raise and name the `fr` call: write `fr.series(...)`, `fr.parallel(...)`, `fr.poles(...)`, `fr.mate(...)`, `fr.earth(...)`, `fr.pair(...)` and `fr.layout.order(...)`. A verb reads its design from its handles, so it takes no design argument. A call whose handles come from two designs raises and names the design to reach through; a unit's interface strip counts as its container's. There is no alias. To rewrite your project, run `just fr-verbs PATH`: it lists each call it would move, and each it skips with the reason, then `just fr-verbs --apply PATH` moves them and adds `import fransys as fr` where it is missing. Only a name bound to a Design in the file moves; skipped calls are yours to fix by hand.
