# Rules

A rule is a command, and building it creates a target:

```python
copy = Rule("cp $in $out")
copied = copy.build("copied.txt", inputs=["in.txt"])
```

`build` returns a `FileTarget` with the output's path, `build/copied.txt`, which other targets can use as an input.

## Inputs and outputs

Inputs are strings and paths relative to the [source directory](directories.md), `FileTarget`s and `PhonyTarget`s. Outputs are relative to the [build directory](directories.md), and building outside it is refused unless `--allow-build-outside-builddir` is given.

Besides `inputs`, which are `$in`, a target can have:

- `implicit`: inputs that aren't in `$in`, such as a script the command runs.
- `order_only`: targets built first, which don't rebuild this target when they change.
- `implicit_outputs`: outputs that aren't in `$out`.

```python
generate = Rule("python3 generate.py > $out", implicit=["generate.py"])
header = generate.build("config.h")

compile = Rule("gcc -Ibuild -c $in -o $out")
main = compile.build("main.o", inputs=["main.c"], order_only=[header])
```

Giving these to the rule applies them to all of its targets. There, `$in` and `$out` in strings are the target's input and output, as in `$out.part-aa` below.

A rule with `single_input=True` builds exactly one input. A rule with `single_output=False` builds several outputs and returns a list, and `return_all_outputs=True` returns both the outputs and the implicit outputs:

```python
pair = Rule("touch $out", single_output=False)
first, second = pair.build("first", "second")

split = Rule(
    "split -l 1 $in $out.part- && touch $out",
    implicit_outputs=["$out.part-aa", "$out.part-ab"],
    single_input=True,
)
outputs, implicit_outputs = split.build(
    "lines", inputs=["lines.txt"], return_all_outputs=True
)
```

## Options

| Option | Meaning |
| --- | --- |
| `description` | Shown while building, followed by the output. |
| `depfile`, `deps` | A file the command writes with more inputs, such as headers, in the format of `deps`: `gcc` or `msvc`. |
| `restat` | Don't rebuild dependent targets if the command didn't change its output. |
| `generator` | Changing the command doesn't rebuild the target, as for Bob's own rule which configures. |
| `pool` | `console` runs the command with the terminal, one at a time. |
| `always` | Run the command in every build. |
| `compile_command` | The command for the [compilation database](cli.md#compdb). |
| `rspfile`, `rspfile_content` | Write `rspfile_content` to `$rspfile`, for long command lines. |

```python
compile = Rule("gcc -MMD -MF $out.d -c $in -o $out", depfile="$out.d", deps="gcc")
main = compile.build("main.o", inputs=["main.c"])

link = Rule("gcc @$rspfile -o $out", rspfile="$out.rsp", rspfile_content="$in")
link.build("main", inputs=[main])
```

`build` also takes a `pool`, and a `dyndep` file for Ninja's dynamic dependencies.

## Phony targets

A phony target groups other targets under a name:

```python
phony("everything", [main, header])
```

## Command outputs

`shell_output_rule` runs a command in every build and writes its output, but only changes the target when the output changed, so dependent targets rebuild only then. Its command fails only with `check=True`:

```python
commit = shell_output_rule("git rev-parse HEAD").build("commit.txt")
```

## Shell commands

`shell` runs a command while configuring and returns its output. The Bobfile runs again whenever the output changes:

```python
user = shell("whoami", strip=True)
```

It fails when the command fails, unless `check=False`. `text=False` returns bytes, and `pool="console"` gives the command the terminal.
