# Tour

This tour builds a small project step by step. Follow along in an empty directory, with a `greeting.txt` to build from:

```bash
mkdir hello
cd hello
echo hello > greeting.txt
```

## Rules

Bob builds the project described by the `Bobfile` in the current directory, which is a [Python script](../reference/bobfiles.md). A [rule](../reference/rules.md) is a command, and building it creates a target:

```python title="Bobfile"
from bob.prelude import *

bob_required_version("0.1.24")

shout = Rule("tr a-z A-Z < $in > $out", description="SHOUT")
loud = shout.build("loud.txt", inputs=["greeting.txt"])

twice = Rule("cat $in $in > $out")
twice.build("twice.txt", inputs=[loud])
```

Build it, and look at what was built:

```bash
bob build
cat build/twice.txt
```

Building again does nothing, and changing `greeting.txt` rebuilds both targets.

## Variables

Every `$name` in a command besides `$in` and `$out` is a [variable](../reference/variables.md), which can be changed for a [scope](../reference/scopes.md):

```python
head = Rule("head -c $bytes $in > $out", variables={"bytes": "2"})
start = head.build("start.txt", inputs=["greeting.txt"])

with head["bytes"].set("1"):
    first = head.build("first.txt", inputs=["greeting.txt"])
```

## Phony targets

A [phony target](../reference/rules.md#phony-targets) names a group of targets:

```python
phony("starts", [start, first])
```

Build only some targets by naming them:

```bash
bob build starts
```

## Files

Running the Bobfile is called [configuring](../reference/bobfiles.md#configuring), and happens again whenever something it used changes. Build every poem in `poems`:

```python
for poem in glob("*.txt", "poems"):
    shout.build(poem, inputs=[poem])
```

```bash
mkdir poems
echo roses are red > poems/roses.txt
bob build
echo violets are blue > poems/violets.txt
bob build
```

The second build configures again, since `poems` changed, and builds only `build/poems/violets.txt`.

## Configs

The Bobfile can read [configs](../reference/configs.md) given on the command line, and the output of [commands](../reference/rules.md#shell-commands):

```python
punctuation = config("PUNCTUATION", default="!")
user = shell("whoami", strip=True)

say = Rule("echo $text > $out")
say.build("hello.txt", variables={"text": f"hello {user}{punctuation}"})
```

Build with a config, in a separate build directory so switching between both builds stays fast:

```bash
bob build -c PUNCTUATION=... --builddir build-calm
cat build-calm/hello.txt
```

## Directories

Inputs are relative to the source directory and outputs to the build directory, and [both can change](../reference/directories.md):

```python
with src_in("poems"), build_in("short"):
    head.build("roses.txt", inputs=["roses.txt"])
```

This builds `build/short/roses.txt` from `poems/roses.txt`.

## Subprojects

Another Bobfile can be [built as its own project](../reference/subprojects.md), with its own configs and build directory:

```bash
mkdir letter
echo dear bob > letter/letter.txt
```

```python title="letter/Bobfile"
from bob.prelude import *

shout = use("shout")
signature = config("SIGNATURE", required=True)

loud = shout.build("loud.txt", inputs=["letter.txt"])
sign = Rule(
    "cat $in > $out && echo $signature >> $out", variables={"signature": signature}
)
export(letter=sign.build("letter.txt", inputs=[loud]))
```

```python
for signature in ["alice", "bob"]:
    letter = subbob("letter", configs={"SIGNATURE": signature}, shout=shout)["letter"]
```

```bash
bob build
cat build/bob/subbob-1-letter/letter.txt
```

Or [included](../reference/subprojects.md#including) as if it was written in place:

```python title="rules.bob"
from bob.prelude import *

count = Rule("wc -w < $in > $out")
```

```python
include("rules.bob")
count.build("words.txt", inputs=[loud])
```

## Plugins

[Plugins](../reference/plugins.md) are Python packages with rules for a language or a tool. [bob-c](https://pypi.org/project/bob-c/) builds C, with [scoped rules](../reference/scopes.md#scoped-rules): `toolchain` chooses the compilers for a scope, and `cflags` is a variable of both the compiling and the linking rule. Add a `hello.c`:

```c title="hello.c"
#include <stdio.h>

int main() {
  puts(GREETING);
  return 0;
}
```

```python
import bob.c as c

bob_required_package_version("bob-c", "0.2.6")

c.toolchain(ccbin="gcc", arbin="ar")
c.cflags.add(['-DGREETING="hello from C"'])
c.binary("hello", sources=["hello.c"])
```

```bash
bob build
./build/hello
```

bob-c gives its rules a [`compile_command`](../reference/rules.md#options), so `bob build` writes `build/compile_commands.json` for editors. Write [one](../reference/cli.md#compdb) for a single target and its dependencies, linked from the current directory:

```bash
bob compdb build/hello
```

## Cleaning

Remove everything Bob built, or clean before building. Options after `--` go to Ninja, and `-j` sets the size of the [jobserver](../reference/jobserver.md):

```bash
bob clean
bob build --clean -j 4 -- -v
```
