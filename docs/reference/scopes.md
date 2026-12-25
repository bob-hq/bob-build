# Scopes

Changing a variable, a directory or another scoped value returns a scope, which undoes the change when it's closed. Combine scopes with `|`, or a list of them with `ScopeStack`:

```python
copy = Rule("cp $flags $in $out", variables={"flags": []})

preserving = copy["flags"].set(["-p"]) | build_in("preserved")
with preserving:
    copy.build("a.txt", inputs=["a.txt"])
```

A scope opened without `with` lasts until the end of the Bobfile, or of the [subproject](subprojects.md) which opened it.

## Scoped values

A `ScopedValue` holds a value which can be changed for a scope:

```python
style = ScopedValue("plain")

with style.set("fancy"):
    assert style.get() == "fancy"
```

`add` changes the value to the current value plus the given one, such as a longer list or string. `get` fails when there is no value, unless `required=False`.

## Scoped rules

A `ScopedRule` is a rule which can be replaced for a scope, with [variables](variables.md) of its own that apply to whichever rule it holds:

```python
greet = ScopedRule(Rule("echo $greeting $name > $out", description="GREET"))
greet["greeting"].set("Hello")

with greet.set(Rule("echo $greeting, $name! > $out")):
    greet.build("ninja.txt", variables={"name": "ninja"})
```

The replacing rule must have the same `single_input` and `single_output`.
