---
hide:
  - navigation
  - toc
---

<p align="center">
    <img src="assets/logo.png" width="300">
</p>

<h1 align="center">Bob</h1>

<h4 align="center">The ergonomic Ninja-based build system.</h4>

Bob builds projects described by Bobfiles, which are Python scripts, with [Ninja](https://ninja-build.org/). Start with the [installation](usage/installation.md) and the [tour](usage/tour.md).

## Goals

Sorted by priority:

- **Writing Bobfiles, writing plugins and rules, and composing Bobfiles** should all be easy and feel Pythonic.
- **Type safety** should allow for a smooth editing experience and easy-to-debug errors.
- **Plugins should be close to the actual commands** rather than lock you in to a specific paradigm.
- **Speed** should be fast.

## Acknowledgements

- [Bake](https://github.com/nmraz/bake/)
- [Kbuild](https://docs.kernel.org/kbuild/)
- [Ninja's configure.py](https://github.com/ninja-build/ninja/blob/master/configure.py)
- Thanks to everyone who helped design Bob, in particular Noam Raz.
