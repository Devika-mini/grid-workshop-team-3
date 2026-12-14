# Grid ensembles starter

## 1. Preflight

From this directory, run:

```sh
make preflight
```

It plays five do-nothing steps on the bundled development grid and prints one summary line.

## 2. Laptop install

`make preflight` needs the environment first. On a Linux laptop, install it with `uv`:

```sh
uv sync
make preflight
```

The measured cold install took 20.43 s, used 344 MiB, and `make preflight` used
223 MiB of peak memory on the build machine. Windows and macOS laptops are
unverified. No Docker image is needed for the laptop path.

## 3. Task briefs

Start at [tasks/README.md](tasks/README.md) and give your coding agent one brief
at a time.
