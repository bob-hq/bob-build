# Plugins

A plugin is a Python package which Bobfiles import, installed alongside Bob, such as [bob-c](https://pypi.org/project/bob-c/) with `uv tool install bob-build --with bob-c`. It defines [scoped rules, values and variables](scopes.md) with defaults, and functions building with them:

```python title="greet.py"
from bob.prelude import *

_scope = plugin_scope()

greet = ScopedRule(Rule("echo $greeting $name > $out", description="GREET"))
greeting = greet["greeting"]
greeting.set("Hello")


def hello(name: str) -> FileTarget:
    return greet.build(f"{name}.txt", variables={"name": name})


_scope.close()
```

A module is imported once, while the first Bobfile importing it runs. Its defaults are scopes left open, which would close when that Bobfile ends, so they are opened inside `plugin_scope`, which must be closed at the end of the module.

Bobfiles use the plugin, and change its defaults where they need to:

```python
import greet

from bob.prelude import *

greet.hello("world")

with greet.greeting.set("Hi"):
    greet.hello("bob")
```

Functions taking inputs accept any `RuleInput.Type`, and `RuleInput.resolve(value, path_only=True)` turns one into a path. Give rules a `compile_command` to add their targets to the [compilation database](cli.md#compdb), and check the plugin's version with [`bob_required_package_version`](bobfiles.md#versions).
