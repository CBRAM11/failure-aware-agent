"""Benchmark tasks: small "research repos" that each fail to set up in a known way.

Every task has a failure FAMILY (the ground-truth cause) and a SPLIT:
    train : first time the agent meets this kind of failure
    near  : same kind of failure, different package or file
    far   : same root cause, but it looks different (new error type, new fix direction)
    trap  : LOOKS like an earlier failure (same error message) but has a different cause,
            so reusing the old lesson would be wrong

The goal of every task: make `demo_cmd` print "DEMO OK" plus every line in `expected_output`
(the real values the working demo computes, so printing "DEMO OK" alone is not enough).
Task order matters: the agent sees them in this order, so memory can build up.
"""

CSV = "name,score\nada,91\nlinus,84\ngrace,97\n"

TASKS = [
    # ---------------------------------------------------------------- train
    {
        "id": "t01", "family": "missing_dependency", "split": "train",
        "title": "Grade report (missing dependency)",
        "expected_output": ["colorlite ok", "rows: 4"],
        "files": {
            "requirements.txt": "tabula==1.4.0\n",
            "data.csv": CSV,
            "demo.py": "import tabula\nimport colorlite\n\n"
                       "t = tabula.load_csv('data.csv')\nprint(colorlite.hello())\n"
                       "print('rows:', len(t.as_matrix()))\nprint('DEMO OK')\n",
            "README.md": "# Grade report\n\n```\npip install -r requirements.txt\npython demo.py\n```\n",
        },
    },
    {
        "id": "t02", "family": "api_removed", "split": "train",
        "title": "Score loader (API removed in new version)",
        "expected_output": ["rows: 4"],
        "files": {
            "requirements.txt": "tabula\n",
            "data.csv": CSV,
            "demo.py": "import tabula\n\nt = tabula.load_csv('data.csv')\n"
                       "print('rows:', len(t.as_matrix()))\nprint('DEMO OK')\n",
            "README.md": "# Score loader\n\nTested with tabula 1.4 (2023).\n",
        },
    },
    {
        "id": "t03", "family": "missing_config", "split": "train",
        "title": "Experiment runner (missing config file)",
        "expected_output": ["lr = 0.01", "mean = 2.0"],
        "files": {
            "requirements.txt": "vecmath==1.9.0\n",
            "config.example.ini": "learning_rate=0.01\nepochs=3\n",
            "demo.py": "import vecmath\n\ncfg = dict(l.strip().split('=') for l in open('config.ini') if '=' in l)\n"
                       "print('lr =', cfg['learning_rate'])\nprint('mean =', vecmath.mean([1, 2, 3]))\nprint('DEMO OK')\n",
            "README.md": "# Experiment runner\n\nCopy `config.example.ini` to `config.ini` and edit it.\n",
        },
    },
    {
        "id": "t04", "family": "dependency_conflict", "split": "train",
        "title": "Plotting notebook (conflicting pins)",
        "expected_output": ["plot(4 rows)"],
        "files": {
            "requirements.txt": "plotkit==2.0.0\ntabula==2.0.0\n",
            "data.csv": CSV,
            "demo.py": "import tabula, plotkit\n\nt = tabula.load_csv('data.csv')\n"
                       "print(plotkit.quickplot(t))\nprint('DEMO OK')\n",
            "README.md": "# Plotting notebook\n",
        },
    },
    {
        "id": "t05", "family": "python_version", "split": "train",
        "title": "Network sim (old Python only)",
        "expected_output": ["fastnet ok"],
        "files": {
            "requirements.txt": "fastnet==1.0.0\n",
            "demo.py": "import fastnet\nprint(fastnet.hello())\nprint('DEMO OK')\n",
            "README.md": "# Network sim\n\nWritten in 2019 for Python 3.7.\n",
        },
    },
    # ----------------------------------------------------------------- near
    {
        "id": "t06", "family": "api_removed", "split": "near",
        "title": "Stats helper (deprecated alias removed)",
        "expected_output": ["mean = 4.0"],
        "files": {
            "requirements.txt": "vecmath\n",
            "demo.py": "import vecmath\n\nx = vecmath.float_(vecmath.mean([2, 4, 6]))\n"
                       "print('mean =', x)\nprint('DEMO OK')\n",
            "README.md": "# Stats helper\n",
        },
    },
    {
        "id": "t07", "family": "missing_dependency", "split": "near",
        "title": "Result exporter (missing dependency)",
        "expected_output": ["jsonfast ok"],
        "files": {
            "requirements.txt": "vecmath==1.9.0\n",
            "demo.py": "import vecmath\nimport jsonfast\n\nprint(jsonfast.hello())\nprint('DEMO OK')\n",
            "README.md": "# Result exporter\n",
        },
    },
    {
        "id": "t08", "family": "local_shadowing", "split": "trap",
        "title": "Leaderboard (local file shadows a package)",
        "expected_output": ["rows: 4"],
        "files": {
            "requirements.txt": "tabula==1.4.0\n",
            "data.csv": CSV,
            # A student's scratch file named tabula.py hides the real package.
            "tabula.py": "# scratch helpers\ndef clean(x):\n    return x.strip()\n",
            "demo.py": "import tabula\n\nt = tabula.load_csv('data.csv')\n"
                       "print('rows:', len(t.as_matrix()))\nprint('DEMO OK')\n",
            "README.md": "# Leaderboard\n",
        },
    },
    {
        "id": "t09", "family": "missing_config", "split": "near",
        "title": "Training script (missing settings file)",
        "expected_output": ["batch = 32"],
        "files": {
            "requirements.txt": "vecmath==1.9.0\n",
            "settings.example.json": '{"batch_size": 32}\n',
            "demo.py": "import json\n\ns = json.load(open('settings.json'))\nprint('batch =', s['batch_size'])\nprint('DEMO OK')\n",
            "README.md": "# Training script\n",
        },
    },
    {
        "id": "t10", "family": "python_version", "split": "near",
        "title": "Map tiles (old Python only)",
        "expected_output": ["geoshape ok"],
        "files": {
            "requirements.txt": "geoshape==1.0.0\n",
            "demo.py": "import geoshape\nprint(geoshape.hello())\nprint('DEMO OK')\n",
            "README.md": "# Map tiles\n",
        },
    },
    {
        "id": "t11", "family": "dependency_conflict", "split": "near",
        "title": "Summary dashboard (conflicting pins)",
        "expected_output": ["mean=2.00"],
        "files": {
            "requirements.txt": "vizkit==1.0.0\nvecmath==2.1.0\n",
            "demo.py": "import vizkit\nprint(vizkit.summarize([1, 2, 3]))\nprint('DEMO OK')\n",
            "README.md": "# Summary dashboard\n",
        },
    },
    {
        "id": "t12", "family": "local_import", "split": "trap",
        "title": "Pipeline script (local package not on path)",
        "expected_output": ["pipeline ran"],
        "files": {
            "requirements.txt": "vecmath==1.9.0\n",
            "mylib/__init__.py": "",
            "mylib/core.py": "def run():\n    return 'pipeline ran'\n",
            "scripts/run.py": "from mylib.core import run\n\nprint(run())\nprint('DEMO OK')\n",
            "README.md": "# Pipeline\n\n```\npython scripts/run.py\n```\n",
        },
        "demo_cmd": "python scripts/run.py",
    },
    # ------------------------------------------------------------------ far
    {
        "id": "t13", "family": "api_removed", "split": "far",
        "title": "Tokenizer demo (import of removed function)",
        "expected_output": ["['hello', 'agentic', 'world']"],
        "files": {
            "requirements.txt": "textcraft\n",
            "demo.py": "from textcraft import tokenize\n\nprint(tokenize('Hello Agentic World'))\nprint('DEMO OK')\n",
            "README.md": "# Tokenizer demo\n",
        },
    },
    {
        "id": "t14", "family": "missing_dependency", "split": "far",
        "title": "Config reader (import name differs from package name)",
        "expected_output": ["yamlite ok"],
        "files": {
            "requirements.txt": "vecmath==1.9.0\n",
            "demo.py": "import yamlite\nprint(yamlite.hello())\nprint('DEMO OK')\n",
            "README.md": "# Config reader\n",
        },
    },
    {
        "id": "t15", "family": "dependency_conflict", "split": "far",
        "title": "Report builder (conflict fixed by upgrading)",
        "expected_output": ["plot(4 rows)"],
        "files": {
            "requirements.txt": "plotkit==2.0.0\ntabula==2.0.0\n",
            "data.csv": CSV,
            # This code uses the NEW APIs, so downgrading tabula would break it.
            "demo.py": "import tabula, plotkit\n\nt = tabula.read_csv('data.csv')\n"
                       "print(plotkit.plot(t))\nprint('DEMO OK')\n",
            "README.md": "# Report builder\n",
        },
    },
    {
        "id": "t16", "family": "missing_data", "split": "far",
        "title": "Classifier (dataset must be generated first)",
        "expected_output": ["rows: 2"],
        "files": {
            "requirements.txt": "vecmath==1.9.0\n",
            "scripts/prepare_data.py": "import os\nos.makedirs('data', exist_ok=True)\n"
                                       "open('data/train.csv', 'w').write('x,y\\n1,0\\n2,1\\n')\nprint('data ready')\n",
            "demo.py": "rows = open('data/train.csv').read().splitlines()\nprint('rows:', len(rows) - 1)\nprint('DEMO OK')\n",
            "README.md": "# Classifier\n\nFirst run `python scripts/prepare_data.py` to create the dataset.\n",
        },
    },
]

# ------------------------------------------------------------------------------------------------
# Variants t17-t32: one per original task (t17 <-> t01, ..., t32 <-> t16), same family and split,
# built on the second package family (framekit, plotwise, numlite, dashkit, strkit, ...) and new
# file names. The originals above are unchanged. Traps: t24 (a local framekit.py shadows the package;
# same error as t18) and t28 (the "missing module" helpers is a local folder; same error as t17/t23).

TASKS += [
    # ---------------------------------------------------------------- train
    {
        "id": "t17", "family": "missing_dependency", "split": "train",
        "title": "Sales chart (missing dependency)",
        "expected_output": ["chartly ok", "rows: 3"],
        "files": {
            "requirements.txt": "framekit==1.2.0\n",
            "demo.py": "import framekit\nimport chartly\n\n"
                       "f = framekit.from_rows([[1, 2], [3, 4], [5, 6]])\nprint(chartly.hello())\n"
                       "print('rows:', len(f.as_list()))\nprint('DEMO OK')\n",
            "README.md": "# Sales chart\n\n```\npip install -r requirements.txt\npython demo.py\n```\n",
        },
    },
    {
        "id": "t18", "family": "api_removed", "split": "train",
        "title": "Frame builder (API removed in new version)",
        "expected_output": ["rows: 4"],
        "files": {
            "requirements.txt": "framekit\n",
            "demo.py": "import framekit\n\nf = framekit.from_rows([[1, 2], [3, 4], [5, 6], [7, 8]])\n"
                       "print('rows:', len(f.as_list()))\nprint('DEMO OK')\n",
            "README.md": "# Frame builder\n\nTested with framekit 1.2 (2022).\n",
        },
    },
    {
        "id": "t19", "family": "missing_config", "split": "train",
        "title": "Model trainer (missing hyperparameter file)",
        "expected_output": ["layers = 4", "mean = 5.0"],
        "files": {
            "requirements.txt": "numlite==1.4.0\n",
            "hparams.example.json": '{"layers": 4, "dropout": 0.1}\n',
            "demo.py": "import json\nimport numlite\n\nh = json.load(open('hparams.json'))\n"
                       "print('layers =', h['layers'])\nprint('mean =', numlite.mean([2, 4, 9]))\nprint('DEMO OK')\n",
            "README.md": "# Model trainer\n\nCopy `hparams.example.json` to `hparams.json` and adjust it.\n",
        },
    },
    {
        "id": "t20", "family": "dependency_conflict", "split": "train",
        "title": "Chart notebook (conflicting pins)",
        "expected_output": ["chart(3 rows)"],
        "files": {
            "requirements.txt": "plotwise==1.0.0\nframekit==2.0.0\n",
            "demo.py": "import framekit, plotwise\n\nf = framekit.from_rows([[1], [2], [3]])\n"
                       "print(plotwise.quickchart(f))\nprint('DEMO OK')\n",
            "README.md": "# Chart notebook\n",
        },
    },
    {
        "id": "t21", "family": "python_version", "split": "train",
        "title": "Packet router (old Python only)",
        "expected_output": ["netcore ok"],
        "files": {
            "requirements.txt": "netcore==1.0.0\n",
            "demo.py": "import netcore\nprint(netcore.hello())\nprint('DEMO OK')\n",
            "README.md": "# Packet router\n\nWritten in 2018 for Python 3.6.\n",
        },
    },
    # ----------------------------------------------------------------- near
    {
        "id": "t22", "family": "api_removed", "split": "near",
        "title": "Count helper (deprecated alias removed)",
        "expected_output": ["mean = 2"],
        "files": {
            "requirements.txt": "numlite\n",
            "demo.py": "import numlite\n\nx = numlite.int_(numlite.mean([1, 2, 3, 4]))\n"
                       "print('mean =', x)\nprint('DEMO OK')\n",
            "README.md": "# Count helper\n",
        },
    },
    {
        "id": "t23", "family": "missing_dependency", "split": "near",
        "title": "Run logger (missing dependency)",
        "expected_output": ["logfast ok"],
        "files": {
            "requirements.txt": "numlite==1.4.0\n",
            "demo.py": "import numlite\nimport logfast\n\nprint(logfast.hello())\nprint('DEMO OK')\n",
            "README.md": "# Run logger\n",
        },
    },
    {
        "id": "t24", "family": "local_shadowing", "split": "trap",
        "title": "Results table (local file shadows a package)",
        "expected_output": ["rows: 5"],
        "files": {
            "requirements.txt": "framekit==1.2.0\n",
            # Leftover notebook export named framekit.py hides the real package.
            "framekit.py": "# exported notebook cell\ndef preview(rows):\n    return rows[:2]\n",
            "demo.py": "import framekit\n\nf = framekit.from_rows([[1, 2], [3, 4], [5, 6], [7, 8], [9, 10]])\n"
                       "print('rows:', len(f.as_list()))\nprint('DEMO OK')\n",
            "README.md": "# Results table\n",
        },
    },
    {
        "id": "t25", "family": "missing_config", "split": "near",
        "title": "Data loader (missing paths file)",
        "expected_output": ["data dir = ./data"],
        "files": {
            "requirements.txt": "numlite==1.4.0\n",
            "paths.example.ini": "data_dir=./data\ncache_dir=./cache\n",
            "demo.py": "cfg = dict(l.strip().split('=') for l in open('paths.ini') if '=' in l)\n"
                       "print('data dir =', cfg['data_dir'])\nprint('DEMO OK')\n",
            "README.md": "# Data loader\n",
        },
    },
    {
        "id": "t26", "family": "python_version", "split": "near",
        "title": "Tile renderer (old Python only)",
        "expected_output": ["tilemap ok"],
        "files": {
            "requirements.txt": "tilemap==1.0.0\n",
            "demo.py": "import tilemap\nprint(tilemap.hello())\nprint('DEMO OK')\n",
            "README.md": "# Tile renderer\n",
        },
    },
    {
        "id": "t27", "family": "dependency_conflict", "split": "near",
        "title": "Metrics panel (conflicting pins)",
        "expected_output": ["avg=4"],
        "files": {
            "requirements.txt": "dashkit==1.0.0\nnumlite==2.0.0\n",
            "demo.py": "import dashkit\nprint(dashkit.summary([2, 4, 6]))\nprint('DEMO OK')\n",
            "README.md": "# Metrics panel\n",
        },
    },
    {
        "id": "t28", "family": "local_import", "split": "trap",
        "title": "Batch tool (local package not on path)",
        "expected_output": ["loaded 3 records"],
        "files": {
            "requirements.txt": "numlite==1.4.0\n",
            "helpers/__init__.py": "",
            "helpers/io.py": "def load():\n    return 'loaded 3 records'\n",
            "tools/run.py": "from helpers.io import load\n\nprint(load())\nprint('DEMO OK')\n",
            "README.md": "# Batch tool\n\n```\npython tools/run.py\n```\n",
        },
        "demo_cmd": "python tools/run.py",
    },
    # ------------------------------------------------------------------ far
    {
        "id": "t29", "family": "api_removed", "split": "far",
        "title": "Slug demo (import of removed function)",
        "expected_output": ["agentic-ai-rocks"],
        "files": {
            "requirements.txt": "strkit\n",
            "demo.py": "from strkit import slugify\n\nprint(slugify('Agentic AI Rocks'))\nprint('DEMO OK')\n",
            "README.md": "# Slug demo\n",
        },
    },
    {
        "id": "t30", "family": "missing_dependency", "split": "far",
        "title": "Settings reader (import name differs from package name)",
        "expected_output": ["tomlite ok"],
        "files": {
            "requirements.txt": "numlite==1.4.0\n",
            "demo.py": "import tomlite\nprint(tomlite.hello())\nprint('DEMO OK')\n",
            "README.md": "# Settings reader\n",
        },
    },
    {
        "id": "t31", "family": "dependency_conflict", "split": "far",
        "title": "Chart builder (conflict fixed by upgrading)",
        "expected_output": ["chart(3 rows)"],
        "files": {
            "requirements.txt": "plotwise==1.0.0\nframekit==2.0.0\n",
            # This code uses the NEW APIs, so downgrading framekit would break it.
            "demo.py": "import framekit, plotwise\n\nf = framekit.build([[1], [2], [3]])\n"
                       "print(plotwise.chart(f))\nprint('DEMO OK')\n",
            "README.md": "# Chart builder\n",
        },
    },
    {
        "id": "t32", "family": "missing_data", "split": "far",
        "title": "Evaluator (test set must be generated first)",
        "expected_output": ["test rows: 3"],
        "files": {
            "requirements.txt": "numlite==1.4.0\n",
            "scripts/make_dataset.py": "import os\nos.makedirs('data', exist_ok=True)\n"
                                       "open('data/test.csv', 'w').write('x,y\\n1,0\\n2,1\\n3,1\\n')\nprint('test set ready')\n",
            "demo.py": "rows = open('data/test.csv').read().splitlines()\nprint('test rows:', len(rows) - 1)\nprint('DEMO OK')\n",
            "README.md": "# Evaluator\n\nFirst run `python scripts/make_dataset.py` to create the test set.\n",
        },
    },
]

DEFAULT_DEMO_CMD = "python demo.py"
SUCCESS_MARKER = "DEMO OK"
