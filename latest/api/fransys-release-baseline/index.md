# Release and verify a frozen baseline (`fr`)

The `fr` names that [Release and verify a frozen baseline](../../guide/release-baseline/index.md) covers.

## Classes

### Release

```python title="Signature"
class Release
```

One release folder under a releases root, read from its manifest.

`name`, `version` and `revision` come from the folder's path. The rest comes from
`baseline/manifest.json`; a folder with no manifest has them empty. `packages` and `part_libraries`
are (name, version) pins, `warnings` the WARNINGs the release was cut with (code, subjects,
message), `files` (path, sha256) pairs. `path` is the folder.
