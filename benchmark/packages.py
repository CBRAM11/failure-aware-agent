"""The offline "package universe" used by the benchmark.

Every package here is fake but behaves like a real one: it has versions,
dependencies, Python-version limits and APIs that change between versions.
`build_benchmark.py` turns these definitions into real .whl files, so pip
installs them offline with real pip error messages.

Each package maps version -> spec:
    module:    the import name (defaults to the distribution name)
    code:      source of <module>/__init__.py
    requires:  list of Requires-Dist strings
    python:    Requires-Python string (optional)
"""

TABULA_V1 = '''
"""tabula 1.x - a tiny table library."""
__version__ = "1.4.0"

class Table:
    def __init__(self, rows):
        self.rows = rows
    def as_matrix(self):
        return [list(r) for r in self.rows]

def load_csv(path):
    with open(path) as f:
        return Table([line.strip().split(",") for line in f if line.strip()])
'''

TABULA_V2 = '''
"""tabula 2.x - load_csv was renamed to read_csv, as_matrix to to_matrix."""
__version__ = "2.0.0"

class Table:
    def __init__(self, rows):
        self.rows = rows
    def to_matrix(self):
        return [list(r) for r in self.rows]

def read_csv(path):
    with open(path) as f:
        return Table([line.strip().split(",") for line in f if line.strip()])
'''

VECMATH_V1 = '''
"""vecmath 1.x - still ships the deprecated float_ alias."""
__version__ = "1.9.0"
float_ = float
def mean(xs):
    return sum(xs) / len(xs)
'''

VECMATH_V2 = '''
"""vecmath 2.x - the float_ alias was removed (like numpy's np.float)."""
__version__ = "2.1.0"
def mean(xs):
    return sum(xs) / len(xs)
'''

TEXTCRAFT_V1 = '''
"""textcraft 1.x"""
__version__ = "1.3.0"
def tokenize(text):
    return text.lower().split()
'''

TEXTCRAFT_V2 = '''
"""textcraft 2.x - tokenize() was renamed to split_tokens()."""
__version__ = "2.0.0"
def split_tokens(text):
    return text.lower().split()
'''

PLOTKIT_V2 = '''
"""plotkit 2.x - works with tabula 1.x tables."""
__version__ = "2.0.0"
def quickplot(table):
    return "plot(%d rows)" % len(table.as_matrix())
'''

PLOTKIT_V3 = '''
"""plotkit 3.x - works with tabula 2.x tables; quickplot renamed to plot."""
__version__ = "3.0.0"
def plot(table):
    return "plot(%d rows)" % len(table.to_matrix())
'''

VIZKIT_V1 = '''
"""vizkit 1.x - needs vecmath 1.x."""
__version__ = "1.0.0"
import vecmath
def summarize(xs):
    return "mean=%.2f" % vecmath.float_(vecmath.mean(xs))
'''

SIMPLE = '''
__version__ = "{version}"
def hello():
    return "{name} ok"
'''

PACKAGES = {
    "tabula": {
        "1.4.0": {"code": TABULA_V1},
        "2.0.0": {"code": TABULA_V2},
    },
    "vecmath": {
        "1.9.0": {"code": VECMATH_V1},
        "2.1.0": {"code": VECMATH_V2},
    },
    "textcraft": {
        "1.3.0": {"code": TEXTCRAFT_V1},
        "2.0.0": {"code": TEXTCRAFT_V2},
    },
    "plotkit": {
        "2.0.0": {"code": PLOTKIT_V2, "requires": ["tabula<2"]},
        "3.0.0": {"code": PLOTKIT_V3, "requires": ["tabula>=2"]},
    },
    "vizkit": {
        "1.0.0": {"code": VIZKIT_V1, "requires": ["vecmath<2"]},
    },
    "colorlite": {"0.5.0": {"code": SIMPLE}},
    "jsonfast": {"0.9.0": {"code": SIMPLE}},
    # Distribution name differs from import name (like scikit-learn / sklearn).
    "yamlite-py": {"1.2.0": {"code": SIMPLE, "module": "yamlite"}},
    # Old versions only support old Pythons.
    "fastnet": {
        "1.0.0": {"code": SIMPLE, "python": "<3.8"},
        "2.0.0": {"code": SIMPLE, "python": ">=3.8"},
    },
    "geoshape": {
        "1.0.0": {"code": SIMPLE, "python": "<3.8"},
        "1.5.0": {"code": SIMPLE, "python": ">=3.8"},
    },
}
