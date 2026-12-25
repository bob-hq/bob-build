# Bobfiles

A Bobfile is a Python script describing how to build a project. `bob build` runs it to write a Ninja file, and then runs Ninja:

```python
from bob.prelude import *

bob_required_version("0.1.24")

compile = Rule("gcc -c $in -o $out", description="CC")
link = Rule("gcc $in -o $out", description="LD")

main = compile.build("main.o", inputs=["main.c"])
link.build("main", inputs=[main])
```

## Configuring

Running the Bobfile is called configuring, and happens again whenever anything it used changes:

- The Bobfile and every Bobfile it [includes or builds](subprojects.md).
- Every Python module it imports, including Bob and its [plugins](plugins.md).
- Files it [reads and directories it globs](directories.md#files).
- The output of [`shell`](rules.md#shell-commands) commands.
- The [configs](configs.md) given on the command line.

Anything else the Bobfile does, such as reading the time or an environment variable, isn't tracked.

## Versions

Fail early when the installed Bob or a plugin is too old or too new:

```python
bob_required_version("0.1.24")
bob_required_package_version("bob-c", "0.2.6")
```

Before 1.0, versions include a patch, the minor version must match and the patch must be at least the given one. From 1.0, the major version must match and the minor must be at least the given one.

## Terminal

Bob shows its own progress while configuring. Run something that needs the terminal, such as a prompt or a progress bar, inside `console`:

```python
import subprocess

with console():
    subprocess.run(["git", "submodule", "update", "--init"], check=True)
```
