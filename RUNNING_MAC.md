# Running OpenGhost Sketches on macOS

This guide explains how to **start** and **stop** the py5 sketches (e.g. `boids.py`,
`lorenz_attractor.py`) on a Mac. For Raspberry Pi setup, see the main [README](README.md).

## One-time setup

The sketches need a Python virtual environment and Java 17.

1. **Install Java 17** (via [Homebrew](https://brew.sh)):
   ```bash
   brew install openjdk@17
   ```
   The `run_mac.sh` script finds this automatically — you do **not** need to symlink it
   into the system Java location.

2. **Create the virtual environment and install dependencies:**
   ```bash
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```

> The finger-tracking sketch (`boids_finger_tracking_mac.py`) also needs a webcam plus the
> `opencv-python` and `mediapipe` packages, which are already in `requirements.txt`.

## Starting a sketch

Use the `run_mac.sh` helper, which sets `JAVA_HOME` and runs the sketch inside `.venv`:

```bash
./run_mac.sh boids.py
```

Other examples:

```bash
./run_mac.sh lorenz_attractor.py
./run_mac.sh boids_finger_tracking_mac.py
```

With no argument it defaults to `lorenz_attractor.py`:

```bash
./run_mac.sh
```

A graphics window (720×720 for the boids sketch) opens and runs until you stop it.

## Stopping a sketch

- **Easiest:** click the sketch window and press the **close button**, or focus it and
  press <kbd>Esc</kbd> (the default py5 quit key).
- **From the terminal that launched it:** press <kbd>Ctrl</kbd>+<kbd>C</kbd>.
- **If it was launched in the background** or the window is unresponsive, kill it by name:
  ```bash
  pkill -f boids.py
  ```
  (Replace `boids.py` with whichever sketch you started.)

## Troubleshooting

- **`Unable to locate a Java Runtime`** — Java 17 isn't installed where the script expects
  it. Confirm `brew install openjdk@17` succeeded and that
  `/opt/homebrew/opt/openjdk@17/bin/java -version` reports version 17.
- **`ModuleNotFoundError: No module named 'py5'`** — the virtual environment isn't set up.
  Re-run the setup step: `.venv/bin/pip install -r requirements.txt`.
- **Nothing happens / no window** — make sure you ran the script from the project root so
  the relative paths to `.venv` and the sketch resolve correctly.
