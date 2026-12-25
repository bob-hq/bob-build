# CLI

Every command takes `--help`. Commands that configure take a build directory (`-B`, by default `build`), a Bobfile (`-f`, by default `Bobfile`) and [configs](configs.md) (`-c KEY=VALUE`, or `--use-current-configs`).

## build

Configure if needed, and build the given targets, or everything:

```bash
bob build
bob build starts
bob build --clean -j 4 -- -v
```

| Option | Meaning |
| --- | --- |
| `--clean` | Clean before building. |
| `-j` | The number of jobs, `0` for unlimited. See [jobserver support](jobserver.md). |
| `--no-provided-jobserver`, `--ignore-existing-jobserver` | See [jobserver support](jobserver.md). |
| `--no-compdb` | Don't update the compilation database. |
| `--symlink-compdb` | Link the compilation database from the current directory. |
| `--no-pretty` | Print Ninja's output as it is. Also set by `BOB_NO_PRETTY`. |
| `--allow-build-outside-builddir` | Allow outputs outside the build directory. |

Options after `--` go to Ninja.

## configure

Write the Ninja file without building. `bob build` does this whenever needed:

```bash
bob configure -c DEBUG=y
```

## compdb

Write the compilation database, `compile_commands.json`, of targets built by rules with a [`compile_command`](rules.md#options), and link it from the current directory unless `--dont-symlink` is given. `bob build` writes it too. Given targets, it includes only them and their dependencies:

```bash
bob compdb build/hello
```

## clean

Remove the build directory, refusing a directory Bob didn't create unless `--force` is given:

```bash
bob clean
```

## completions

Install shell completions for targets and configs, currently for fish:

```bash
bob completions --shell fish
```
