# Directories

Inputs are relative to the source directory, which starts as the directory containing the Bobfile. Outputs are relative to the build directory, which starts as `build`. Both can change for a scope:

```python
with src_in("src"), build_in("out"):
    Rule("cp $in $out").build("a.txt", inputs=["a.txt"])
```

This copies `src/a.txt` to `build/out/a.txt`. Inside it, `srcdir()` is `src`, `builddir()` is `build/out`, and `rootdir()` is `..`, the way back from the source directory to the directory Bob runs in.

## Files

Read files and glob directories while configuring, so the Bobfile runs again when they change:

```python
import json

settings = json.loads(read("settings.json", text=True))
sources = glob("**/*.c", "src")
```

`read` returns bytes, unless `text=True`. `glob` matches a pattern in a directory, by default the source directory, and returns sorted paths relative to the source directory, leaving out the build directory.
