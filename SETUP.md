# Environment Setup

Your box (WSL / Ubuntu, Python 3.12) does **not** yet have `pip`, the `venv`
module, or the ML libraries. This is a one-time fix and it needs your password
(a `sudo` step), so **you** run these — I can't run `sudo` for you.

## Step 1 — Install the Python venv + pip system package (needs your password)

Run this in the terminal (or type it at the Claude prompt prefixed with `!`):

```bash
sudo apt update && sudo apt install -y python3.12-venv python3-pip
```

## Step 2 — Create and activate a virtual environment

A "virtual environment" is just a private folder of Python packages for this
project, so installs don't touch the system Python. Analogous to keeping each
design's tool setup in its own workarea.

```bash
cd "/home/mmzarif/physical design"
python3 -m venv .venv
source .venv/bin/activate      # you'll see (.venv) appear in your prompt
```

## Step 3 — Install the libraries

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

## Step 4 — Launch the notebook

```bash
jupyter notebook postroute_prediction.ipynb
```

That opens in your browser. Run cells top-to-bottom with **Shift+Enter**.

---

### Quick check it worked

```bash
python3 -c "import sklearn, pandas, matplotlib; print('OK', sklearn.__version__)"
```

### Every new terminal session

Re-activate the environment before working:

```bash
cd "/home/mmzarif/physical design" && source .venv/bin/activate
```

### If `sudo apt` is not an option on your machine

Alternative without system packages — install Miniconda in your home dir
(no root needed), then `conda create -n pd python=3.12` and
`pip install -r requirements.txt`. Ask me and I'll write the exact steps.
