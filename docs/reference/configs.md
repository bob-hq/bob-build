# Configs

Configs are strings given on the command line:

```bash
bob build -c NAME=bob -c DEBUG=y
```

The Bobfile reads them with `config`:

```python
name = config("NAME", required=True)
debug = config("DEBUG")
optimization = config("OPTIMIZATION", default="2")
```

A config that wasn't given is `None` or its default, and a required one fails. Giving a config the Bobfile never reads fails too, which catches typos.

Bob saves the configs in the build directory, and the next `bob build` without `-c` builds without configs. Build with the saved configs instead:

```bash
bob build --use-current-configs
```

Changing configs reconfigures, so builds with different configs are faster in separate build directories:

```bash
bob build -c DEBUG=y --builddir build-debug
```
