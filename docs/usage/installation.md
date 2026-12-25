# Installation

Install Bob with [uv](https://docs.astral.sh/uv/), together with the [plugins](../reference/plugins.md) your projects use, such as [bob-c](https://pypi.org/project/bob-c/):

```bash
uv tool install --upgrade bob-build --with bob-c
```

Install shell completions for targets and configs, currently for fish:

```bash
bob completions --shell fish
```
