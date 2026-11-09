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

DEFAULT_DEMO_CMD = "python demo.py"
SUCCESS_MARKER = "DEMO OK"
