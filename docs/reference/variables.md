# Variables

Every `$name` in a rule's command, depfile, description, compile command or response file content is a variable. Ninja provides `$in`, `$out` and, for rules with a response file, `$rspfile`. Every other variable needs a value before a target is built, and Ninja's own variables such as `description` and `pool` can't be used as names.

## Values

Give a value in the rule, when building, or for a scope of the Bobfile:

```python
copy = Rule("cp $flags $in $out", variables={"flags": []})
copy.build("plain", inputs=["main.c"])
copy.build("preserved", inputs=["main.c"], variables={"flags": ["-p"]})

with copy["flags"].set(["-p"]), copy["flags"].add(["-v"]):
    copy.build("verbose", inputs=["main.c"])
```

This runs `cp main.c build/plain`, `cp -p main.c build/preserved` and `cp -p -v main.c build/verbose`. `copy["flags"].get()` returns the current value. A value is used when a target is built, so changing it later doesn't change earlier targets. `Variable("flags", copy, another)` changes a variable of several rules at once.

## Quoting

A string is put into the command as it is, and the shell splits it. A path or a target becomes a single quoted argument, and so does every element of a list:

```python
from pathlib import Path

echo = Rule("echo $message > $out")
echo.build("string", inputs=["my file"], variables={"message": "$$HOME and $in"})
echo.build(
    "list",
    inputs=["my file"],
    variables={"message": ["$$HOME", "two  spaces", Path("my file")]},
)
```

These run:

```bash
echo $HOME and 'my file' > build/string
echo '$HOME' 'two  spaces' 'my file' > build/list
```

## Dollar signs

In values, inputs and outputs, `$$` is a literal `$`. `$in` and `$out` are replaced by the target's input and output when it has exactly one, quoted in strings. Any other `$` is an error.
