# Jobserver support

A jobserver shares a number of job slots between processes, so Make, Cargo or another Bob building inside a build don't run more jobs than requested.

## Providing a jobserver

`bob build` runs a jobserver with `-j` slots (by default the number of CPUs), which Ninja and every command it runs use:

```bash
bob build -j 8
```

Run without one, passing `-j` only to Ninja:

```bash
bob build --no-provided-jobserver -j 8
```

`-j 0` runs as many jobs as possible, without a jobserver.

## Using a running jobserver

When Bob runs inside a jobserver, such as one from `make -j`, it uses that one, and `-j` is an error. Make passes its jobserver only to commands starting with `+`:

```make
all:
	+bob build
```

Ignore the running jobserver and provide a new one:

```bash
bob build --ignore-existing-jobserver -j 8
```
