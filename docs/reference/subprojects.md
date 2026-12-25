# Subprojects

Another Bobfile is given as a directory containing a `Bobfile`, or as a path to one.

## Including

`include` runs another Bobfile as if it was written in place. Its source directory is the directory containing it, and the names it defines are available afterwards:

```python
include("common/rules.bob")
touch.build("touched")
```

## Building

`subbob` builds another Bobfile as its own project:

```python
copy = Rule("cp $in $out")

plain = subbob("library", copy=copy)
spicy = subbob("library", configs={"FLAVOR": "spicy"}, copy=copy, suffix="-spicy")
```

The subproject gets only the configs given to it, and the other keyword arguments with `use`. It returns what it exports:

```python title="library/Bobfile"
from bob.prelude import *

copy = use("copy")
suffix = use("suffix", required=False, default="")

export(
    copied=copy.build(f"copied{suffix}.txt", inputs=["in.txt"]), flavor=config("FLAVOR")
)
```

Here `plain["copied"]` is `build/bob/subbob-1-library/copied.txt`, since every subproject gets its own build directory. With `unique_builddir=False`, it shares the build directory of the Bobfile building it.

Scopes the subproject opens without `with` are closed when it ends.
