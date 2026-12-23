> built 2026-12-23 17:39 UTC from 45c6f4e (main) · typola 0.1.10. Details: build_info.json

# index.html.md

# typola

Probabilistic models over linguistic typology source data (WALS, Grambank, …).

- **Live demo** (web UI): https://thorwhalen-typola.hf.space/
- **PyPI**: https://pypi.org/project/typola/

**The core idea** is separation of concerns:

- **Data prep** — acquire and canonicalize. Raw CLDF datasets → pandas DataFrames, via one generic loader that works for WALS, Grambank, APiCS, and any other CLDF StructureDataset.
- **Count-to-probability estimators** — first-class, pluggable, comparable. MLE, Laplace, Jeffreys, Dirichlet-Multinomial, empirical-Bayes, mixtures — pick one, configure it, or plug in your own. Same API.
- **Probabilistic models** — `Marginal P(parameter|condition)` and `Conditional P(target|given)` built from counts + an estimator.
- **Query / drill-down** — one entry point (`query`) plus a few small utilities (`compare_estimators`, `cross_validate_estimators`, `rank_associations`, `compare_conditions`) for actually interrogating the model.

You can use any layer on its own. The prep layer is just pandas — no probabilistic-model imports required.

## Install

```bash
pip install -e .
# with optional bayesian extras (ba + spyn):
pip install -e '.[bayesian]'
# with web UI backend:
pip install -e '.[web]'
```

## Web UI

A React probability-console frontend (zodal + shadcn) ships in `webapp/`:

```bash
# 1. Start the API (from repo root):
python -m webapp.api.main
# 2. Start the UI:
cd webapp/ui && npm install && npm run dev
# open http://127.0.0.1:5173
```

See `webapp/README.md` for details.

## 60-second tour

```python
from typola import load, query, estimators
from typola.query import (
    compare_estimators,
    cross_validate_estimators,
    rank_associations,
)

# 1. Load a typology. Downloaded & cached on first call.
wals = load("wals")
# Typology(name='wals', n_languages=3573, n_parameters=192, n_codes=1143, n_values=76475)

# 2. P(Order of Subject and Verb) globally — Jeffreys smoothing.
d = query(wals, target="81A", estimator=estimators.jeffreys())
d.top_k(4)
#              name  count  probability
# 81A-1         SOV    564     0.409206
# 81A-2         SVO    488     0.354114
# 81A-7  No dominant    189     0.137369
# 81A-3         VSO     95     0.069228

# 3. Condition on language metadata.
query(wals, target="81A", condition={"Family": "Niger-Congo"}).top_k(3)
#              name  count  probability
# 81A-2         SVO    277     0.911
# 81A-7  No dominant     20     0.066
# 81A-1         SOV      4     0.013

# 4. Full conditional P(target | given) — a CPT.
cpt = query(wals, target="83A", given="81A", estimator=estimators.laplace(0.5))
cpt.as_matrix()  # DataFrame, rows sum to 1
cpt.p_given("81A-2")  # row distribution when subject–verb order is SVO
cpt.mutual_information()  # bits

# 5. Compare estimators on the same question.
compare_estimators(
    wals,
    target="81A",
    condition={"Family": "Austronesian"},
    estimators=[
        estimators.mle(),
        estimators.jeffreys(),
        estimators.empirical_bayes(wals.counts("81A").values, strength=20),
    ],
)

# 6. Actually test which estimator is best — cross-validated log-likelihood.
cross_validate_estimators(
    wals,
    target="81A",
    estimators=[
        estimators.mle(),
        estimators.laplace(0.1),
        estimators.laplace(0.5),
        estimators.laplace(1.0),
        estimators.empirical_bayes(wals.counts("81A").values, strength=20),
    ],
    n_folds=5,
    random_state=0,
    condition={"Family": "Austronesian"},
)
#                                                             log_likelihood  perplexity
# laplace(alpha=1.0)                                                -44.2886      3.7548
# laplace(alpha=0.5)                                                -44.3577      3.7648
# laplace(alpha=0.1)                                                -44.8365      3.8244
# empirical_bayes(global_counts=..., strength=20.0)                 -45.3420      3.8896
# mle()                                                             -52.9648      5.2109

# 7. Drill down: which parameters are most informative about Subject–Verb order?
rank_associations(wals, target="81A", top_k=5, estimator=estimators.laplace(0.5))
#   parameter_id  parameter_name                                         mutual_information  n_languages
# 0         83A  Order of Object and Verb                                             1.06         1368
# 1         84A  Order of Object, Oblique, and Verb                                   0.99          486
# 2         97A  Rel. between OV and AdjN                                             0.97         1190
# 3         95A  Rel. between OV and AdpN                                             0.96         1039
# 4         96A  Rel. between OV and RelN                                             0.91          807
```

Run `python misc/example_bakeoff.py` for the same flow in full.

## Architecture

```default
typola
├── sources/      ← source catalog (WALS, Grambank, ...) + downloader
├── prep/         ← CLDF → Typology → dol stores
├── estimators/   ← count → probability: MLE, Laplace, Jeffreys, Dirichlet, ...
├── models/       ← Distribution, Marginal, Conditional
└── query/        ← query(), compare_estimators(), cross_validate_estimators(), rank_associations(), compare_conditions()
```

Each layer only depends on the ones above it in the list — so you can use the prep layer without any probabilistic code, or you can use estimators on counts from any other source (not just typola).

## Data sources

Currently registered:

| Name       | License      | Source                                                                          |
|------------|--------------|---------------------------------------------------------------------------------|
| `wals`     | CC BY-NC 4.0 | [https://wals.info/](https://wals.info/) — Dryer & Haspelmath 2013              |
| `grambank` | CC BY 4.0    | [https://grambank.clld.org/](https://grambank.clld.org/) — Skirgård et al. 2023 |

Register more with:

```python
from typola.sources import register_source, SourceSpec

register_source(
    SourceSpec(
        name="apics",
        url="https://github.com/cldf-datasets/apics/archive/refs/heads/master.zip",
        citation="...",
        license="CC-BY-4.0",
        archive_type="zip",
        strip_components=1,
    )
)
```

The loader handles any CLDF StructureDataset that provides `languages.csv`, `parameters.csv`, `codes.csv`, `values.csv`.

## Custom estimators

Subclass `Estimator` or just provide any callable with a `.name` attribute:

```python
from dataclasses import dataclass, field
from typola.estimators import Estimator
import numpy as np


@dataclass(frozen=True, repr=False)
class _HaldaneMix(Estimator):
    name: str = "haldane_mix"
    params: dict = field(default_factory=lambda: {"alpha": 0.01})

    def _estimate(self, counts):
        a = self.params["alpha"]
        smoothed = counts + a
        return smoothed / smoothed.sum()


estimators_under_test = [_HaldaneMix(), estimators.jeffreys(), ...]
```

## Citing data sources

Every `Typology` carries a `.citation` string. Cite it in any downstream output.

- **WALS** requires attribution (CC BY-NC 4.0), no commercial use.
- **Grambank** is CC BY 4.0.

## Maintainer skill

`skills/typola-dev/` is an AI-agent skill holding the operational know-how for
maintaining typola: publishing a version to PyPI, refreshing or updating the
Hugging Face Space, the Dockerfile pin convention, and the CLDF source URL
pattern. Its `scripts/` are runnable on their own. It is a maintainer skill, not
something a user of the package needs.

`.claude/skills/typola-dev` is a relative symlink to it, so Claude Code finds it
when working in this repository; `gh skill` finds the real files under `skills/`.

## License

MIT.


# api.html.md

# API reference

| [`typola`](_autosummary/typola.html.md#module-typola)   | typola: probabilistic models over linguistic typology source data.   |
|-------------------------------------------------------------------------|----------------------------------------------------------------------|


# _autosummary/typola.html.md

# typola

typola: probabilistic models over linguistic typology source data.

Public API organized in layers that can be used independently:

- `typola.sources`   — describe and acquire raw typology datasets (WALS, Grambank, …)
- `typola.prep`      — parse raw CLDF data into a canonical `Typology`
- `typola.estimators`— pluggable count-to-probability strategies (MLE, Laplace, Jeffreys, …)
- `typola.models`    — probabilistic models: marginal, conditional, joint
- `typola.query`     — high-level querying / drill-down API

Typical usage:

```default
from typola import load, query, estimators

wals = load("wals")                       # → Typology
dist = query(wals, target="81A",          # Order of Subject and Verb
             given={"family": "Austronesian"},
             estimator=estimators.laplace(alpha=0.5))
dist.to_frame()                           # DataFrame of (code, name, prob)
```

### Functions

| [`load`](_autosummary/typola.html.md#typola.load)(name_or_spec, \*[, local_path, ...])      | Load a typology by name.                                             |
|-------------------------------------------------------------------------------------------------|----------------------------------------------------------------------|
| [`load_from_cldf_dir`](_autosummary/typola.html.md#typola.load_from_cldf_dir)(path, \*[, name, citation]) | Alias: load a typology from a local CLDF directory with no download. |
| [`query`](_autosummary/typola.html.md#typola.query)(typology, target, \*[, given, ...])      | Ask a probabilistic question about the typology.                     |

### Classes

| [`Typology`](_autosummary/typola.html.md#typola.Typology)(name, languages, parameters, codes, ...)   | A categorical typology dataset in canonical form.          |
|------------------------------------------------------------------------------------------------------|------------------------------------------------------------|
| [`Conditional`](_autosummary/typola.html.md#typola.Conditional)(typology, target, given, \*[, ...])     | CPT for P(target | given), over languages of the typology. |
| [`Marginal`](_autosummary/typola.html.md#typola.Marginal)(typology, parameter, \*[, ...])            | Build a `Distribution` over one parameter's values.        |

### *class* typola.Conditional(typology, target, given, `*`, condition=None, parameter_conditions=None, estimator=None, drop_missing=True)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

CPT for P(target | given), over languages of the typology.

Each row is a value of the `given` parameter; the row is a
`Distribution` over values of the `target` parameter, built from
the joint count table by applying the estimator row-wise.

The matrix form is also exposed as a DataFrame via `.as_matrix()`.

### Example

```pycon
>>> from typola import load, estimators
>>> from typola.models import Conditional
>>> wals = load("wals")
>>> cpt = Conditional(wals, target="83A", given="82A",
...                   estimator=estimators.laplace(0.5))
>>> cpt.as_matrix().head()         # rows = 82A codes, cols = 83A codes
>>> cpt.p_given("82A-1").top_k(3)  # distribution over 83A when 82A=82A-1
```

#### as_matrix()

CPT as a DataFrame (rows = given code, cols = target code).

* **Return type:**
  `DataFrame`

#### mutual_information(`*`, base=2.0)

Pointwise MI I(target; given) in bits.

Computed from the estimator-smoothed joint via row-normalized CPT and
the corresponding marginal over `given`. Useful for ranking which
parameter pairs actually co-vary.

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### p_given(given_value)

Distribution over target values given `given_value`.

* **Return type:**
  [`Distribution`](_autosummary/typola.models.distribution.html.md#typola.models.distribution.Distribution)

### *class* typola.Marginal(typology, parameter, `*`, condition=None, parameter_conditions=None, estimator=None, drop_missing=True)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Build a `Distribution` over one parameter’s values.

This is the entry point for `P(parameter value | condition)`. The
condition is any filter on language metadata columns (see
`Typology.filter_languages`). The count→probability strategy is
specified by `estimator`.

### Example

```pycon
>>> from typola import load, estimators
>>> from typola.models import Marginal
>>> wals = load("wals")
>>> dist = Marginal(
...     wals, "81A",
...     condition={"Family": "Austronesian"},
...     estimator=estimators.laplace(0.5),
... ).distribution
>>> dist.top_k(3)
```

### *class* typola.Typology(name, languages, parameters, codes, values, citation='', metadata=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A categorical typology dataset in canonical form.

#### name

Short identifier like `"wals"` or `"grambank"`.

* **Type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

#### languages

One row per language. Indexed by `Language_ID`. Expected columns include
`Name`, `Macroarea`, `Latitude`, `Longitude`, `Glottocode`, `Family`.

* **Type:**
  pd.DataFrame

#### parameters

One row per parameter (grammatical feature). Indexed by `Parameter_ID`.
Expected columns: `Name`, `Description`.

* **Type:**
  pd.DataFrame

#### codes

One row per possible value for a parameter. Indexed by `Code_ID`.
Expected columns: `Parameter_ID`, `Name`, `Description`, `Number`.

* **Type:**
  pd.DataFrame

#### values

Long-format observations: one row per (language, parameter) with the observed
value. Columns: `Language_ID`, `Parameter_ID`, `Value`, `Code_ID`, and any
source/comment columns.

* **Type:**
  pd.DataFrame

#### citation

A bibliographic citation string for the dataset.

* **Type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str), optional

#### metadata

Any additional metadata (CLDF metadata JSON, download info, etc.).

* **Type:**
  [*dict*](https://docs.python.org/3/builtins/stdtypes.html#dict), optional

#### code_labels(parameter)

Series mapping Code_ID → human-readable name for a parameter.

* **Return type:**
  `Series`

#### counts(parameter, `*`, condition=None, parameter_conditions=None, drop_missing=True)

Count languages by code for a parameter, optionally conditioned.

Returns a Series indexed by `Code_ID` (for parameters that use codes)
or by raw `Value` (when no codes are defined), with integer counts.
Codes present in the parameter’s code table but not observed are
included with count 0.

* **Parameters:**
  * **parameter** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Parameter ID or name (via `parameter_id`).
  * **condition** ([`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Filter on `languages` columns, see `filter_languages`.
  * **parameter_conditions** ([`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Filter to languages whose other-parameter values match, see
    `filter_languages`.
  * **drop_missing** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – If True, ignore rows with NaN / missing / “?” values (common in Grambank).
* **Return type:**
  `Series`

#### filter_languages(condition=None, `*`, parameter_conditions=None)

Return Language_IDs matching language-metadata AND parameter-value conditions.

* **Parameters:**
  * **condition** ([`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – 

    Filter on `languages` columns, `{column: value_or_iterable_or_callable}`:
    - scalar (str / int / bool) → exact match
    - list/tuple/set → membership
    - callable → predicate applied to the column value
  * **parameter_conditions** ([`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – 

    Filter to languages whose values for given parameters match.
    Keys are parameter IDs or names; values can be a single code ID,
    a Value, or an iterable of acceptable codes/values. Example:
    ```default
    parameter_conditions={"83A": "83A-2"}            # OV order
    parameter_conditions={"81A": ["81A-1", "81A-2"]} # SOV or SVO
    ```
  * **IDs.** (*An empty/None condition + empty parameter_conditions → all language*)
* **Return type:**
  `Index`

#### joint_counts(param_a, param_b, `*`, condition=None, parameter_conditions=None, drop_missing=True)

Co-occurrence count table for two parameters.

Rows = codes of `param_a`, columns = codes of `param_b`. Counts are
over languages that have non-missing values for both parameters.

* **Return type:**
  `DataFrame`

#### parameter_id(key)

Resolve a parameter by ID or by (case-insensitive) name prefix.

Raises KeyError if nothing matches.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### *property* parameter_names *: Series*

Series mapping Parameter_ID → Name.

#### values_for(parameter)

Return the values DataFrame filtered to a single parameter.

* **Return type:**
  `DataFrame`

### typola.load(name_or_spec, `*`, local_path=None, download_if_missing=True, verbose=True)

Load a typology by name.

* **Parameters:**
  * **name_or_spec** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`SourceSpec`](_autosummary/typola.sources.base.html.md#typola.sources.base.SourceSpec)) – The registered name (e.g. `"wals"`) or a spec object.
  * **local_path** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – If given, skip download/cache and load from this directory instead.
    The path can point at the CLDF directory or any ancestor up to the
    dataset root.
  * **download_if_missing** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – If False and the source is not cached, raise instead of downloading.
* **Return type:**
  [`Typology`](_autosummary/typola.prep.canonical.html.md#typola.prep.canonical.Typology)

### typola.load_from_cldf_dir(path, `*`, name=None, citation='')

Alias: load a typology from a local CLDF directory with no download.

* **Return type:**
  [`Typology`](_autosummary/typola.prep.canonical.html.md#typola.prep.canonical.Typology)

### typola.query(typology, target, `*`, given=None, given_value=None, condition=None, parameter_conditions=None, estimator=None, drop_missing=True)

Ask a probabilistic question about the typology.

* **Parameters:**
  * **typology** ([`Typology`](_autosummary/typola.prep.canonical.html.md#typola.prep.canonical.Typology))
  * **target** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Parameter ID or name to ask about.
  * **given** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Parameter ID or name to condition on. If given without `given_value`,
    the full CPT is returned. With `given_value`, the row distribution
    is returned.
  * **given_value** ([`Any`](https://docs.python.org/3/library/typing.html#typing.Any) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – A specific code/value of the `given` parameter.
  * **condition** ([`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Filter on language metadata (see `Typology.filter_languages`).
  * **estimator** ([`Estimator`](_autosummary/typola.estimators.base.html.md#typola.estimators.base.Estimator) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Count-to-probability strategy. Defaults to Jeffreys.
* **Return type:**
  [`Distribution`](_autosummary/typola.models.distribution.html.md#typola.models.distribution.Distribution) | [`Conditional`](_autosummary/typola.models.conditional.html.md#typola.models.conditional.Conditional)
* **Returns:**
  * *Distribution* – When `given` is None, or `given` and `given_value` are both set.
  * *Conditional* – When `given` is a parameter and `given_value` is omitted.

### Modules

| [`sources`](_autosummary/typola.sources.html.md#module-typola.sources)       | Descriptors and downloaders for typology datasets.   |
|--------------------------------------------------------------------------------------|------------------------------------------------------|
| [`estimators`](_autosummary/typola.estimators.html.md#module-typola.estimators) | Pluggable count-to-probability estimators.           |
| [`data_dir`](_autosummary/typola.data_dir.html.md#module-typola.data_dir)     | User-data directory resolution.                      |
| [`models`](_autosummary/typola.models.html.md#module-typola.models)         | Probabilistic models over a `Typology`.              |
| [`prep`](_autosummary/typola.prep.html.md#module-typola.prep)             | Data preparation: raw source → canonical `Typology`. |


# _autosummary/typola.sources.html.md

# typola.sources

Descriptors and downloaders for typology datasets.

Each source is a small immutable object: name, download URL, expected
top-level directory after unzip, citation, license. Downloaders cache
under `typola.data_dir.cache_dir()`.

Add your own sources with `register_source(SourceSpec(...))`.

### Functions

| `get_source`(name)                                                     |                                                                 |
|------------------------------------------------------------------------|-----------------------------------------------------------------|
| `list_sources`()                                                       |                                                                 |
| [`register_source`](_autosummary/typola.sources.html.md#typola.sources.register_source)(spec) | Register a source so `get_source` and `load(name)` can find it. |

### Classes

| [`SourceSpec`](_autosummary/typola.sources.html.md#typola.sources.SourceSpec)(name, url[, citation, license, ...])   | Describe a typology dataset that can be loaded into a `Typology`.   |
|----------------------------------------------------------------------------------------------------|---------------------------------------------------------------------|

### *class* typola.sources.SourceSpec(name, url, citation='', license='', archive_type='auto', strip_components=0, loader=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Describe a typology dataset that can be loaded into a `Typology`.

#### name

Short identifier used everywhere else (`"wals"`, `"grambank"`, …).

* **Type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

#### url

Direct download URL for a zip/tarball.

* **Type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

#### citation

Citation string to include with derived outputs.

* **Type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

#### license

License of the dataset (e.g. “CC-BY-NC-4.0”).

* **Type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

#### archive_type

`"zip"` or `"tar.gz"`. Auto-detected from URL if left as `"auto"`.

* **Type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

#### strip_components

Top-level directory entries to strip after extraction (for archives
that wrap everything in a single dir named after the release).

* **Type:**
  [*int*](https://docs.python.org/3/builtins/functions.html#int)

#### download(`*`, force=False, verbose=True)

Download & extract the source archive. Returns the extraction root.

The archive is extracted beside its final place and moved there when it is
complete, so a download that fails leaves the cache as it was.

* **Return type:**
  [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)

### typola.sources.register_source(spec)

Register a source so `get_source` and `load(name)` can find it.

* **Return type:**
  [`SourceSpec`](_autosummary/typola.sources.base.html.md#typola.sources.base.SourceSpec)

### Modules

| [`base`](_autosummary/typola.sources.base.html.md#module-typola.sources.base)       | Source specification & registry.        |
|----------------------------------------------------------------------------------------|-----------------------------------------|
| [`catalog`](_autosummary/typola.sources.catalog.html.md#module-typola.sources.catalog) | Catalog of known typology data sources. |


# _autosummary/typola.sources.base.html.md

# typola.sources.base

Source specification & registry.

A source is a handle for one typology dataset — enough metadata to
download it, cite it, and load it, but no data.

### Functions

| `get_source`(name)                                                     |                                                                 |
|------------------------------------------------------------------------|-----------------------------------------------------------------|
| `list_sources`()                                                       |                                                                 |
| [`register_source`](_autosummary/typola.sources.base.html.md#typola.sources.base.register_source)(spec) | Register a source so `get_source` and `load(name)` can find it. |

### Classes

| [`SourceSpec`](_autosummary/typola.sources.base.html.md#typola.sources.base.SourceSpec)(name, url[, citation, license, ...])   | Describe a typology dataset that can be loaded into a `Typology`.   |
|----------------------------------------------------------------------------------------------------|---------------------------------------------------------------------|

### *class* typola.sources.base.SourceSpec(name, url, citation='', license='', archive_type='auto', strip_components=0, loader=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Describe a typology dataset that can be loaded into a `Typology`.

#### name

Short identifier used everywhere else (`"wals"`, `"grambank"`, …).

* **Type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

#### url

Direct download URL for a zip/tarball.

* **Type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

#### citation

Citation string to include with derived outputs.

* **Type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

#### license

License of the dataset (e.g. “CC-BY-NC-4.0”).

* **Type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

#### archive_type

`"zip"` or `"tar.gz"`. Auto-detected from URL if left as `"auto"`.

* **Type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

#### strip_components

Top-level directory entries to strip after extraction (for archives
that wrap everything in a single dir named after the release).

* **Type:**
  [*int*](https://docs.python.org/3/builtins/functions.html#int)

#### download(`*`, force=False, verbose=True)

Download & extract the source archive. Returns the extraction root.

The archive is extracted beside its final place and moved there when it is
complete, so a download that fails leaves the cache as it was.

* **Return type:**
  [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)

### typola.sources.base.register_source(spec)

Register a source so `get_source` and `load(name)` can find it.

* **Return type:**
  [`SourceSpec`](_autosummary/typola.sources.base.html.md#typola.sources.base.SourceSpec)


# _autosummary/typola.sources.catalog.html.md

# typola.sources.catalog

Catalog of known typology data sources.

Only includes sources with stable public download URLs and permissive-enough
licensing for research use. Users can register more sources with
`register_source(SourceSpec(...))`.

Additional CLDF datasets worth considering (not auto-registered here, but the
same loader should work once you pass a download URL):

- APiCS (Atlas of Pidgin and Creole Language Structures)
- SAILS (South American Indigenous Language Structures)
- PHOIBLE (phonological inventories)
- Lexibank cross-linguistic lexical databases


# _autosummary/typola.estimators.html.md

# typola.estimators

Pluggable count-to-probability estimators.

An *estimator* is a callable that converts a vector of non-negative counts
into a probability distribution (non-negative, sums to 1). The key idea
is that the count→probability step is swappable — so you can easily try
several strategies and test which works best for your task.

## Canonical estimators

- `mle`               — raw proportions (zero probability for unobserved events)
- `laplace(alpha)`    — add-alpha smoothing with a uniform pseudocount
- `jeffreys()`        — Laplace with alpha=0.5 (the Jeffreys-prior Dirichlet)
- `dirichlet(prior)`  — posterior mean under a configurable Dirichlet prior
- `empirical_bayes(global_counts, strength)` — prior built from global counts
- `mix(*(weight, est))` — linear combination of any number of estimators

All are pure callables that accept `np.ndarray` **or** `pd.Series` and
preserve the index of a Series. They all have a `.name` attribute and a
`.params` dict so runs are self-describing.

### Functions

| [`dirichlet`](_autosummary/typola.estimators.html.md#typola.estimators.dirichlet)([prior])                             | Posterior mean under a Dirichlet prior.                                   |
|-------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------|
| [`empirical_bayes`](_autosummary/typola.estimators.html.md#typola.estimators.empirical_bayes)(global_counts, \*[, strength]) | Smooth local counts toward a global empirical distribution.               |
| [`held_out_score`](_autosummary/typola.estimators.html.md#typola.estimators.held_out_score)(estimator, counts_train, ...)   | Fit an estimator on `counts_train` and score it on `counts_test`.         |
| [`jeffreys`](_autosummary/typola.estimators.html.md#typola.estimators.jeffreys)()                                     | Jeffreys prior: symmetric Dirichlet with alpha_i = 0.5 for all i.         |
| [`kl_divergence`](_autosummary/typola.estimators.html.md#typola.estimators.kl_divergence)(p, q, \*[, eps])                 | KL(p || q) between two probability vectors.                               |
| [`laplace`](_autosummary/typola.estimators.html.md#typola.estimators.laplace)([alpha])                               | Add-alpha smoothing.                                                      |
| [`log_likelihood`](_autosummary/typola.estimators.html.md#typola.estimators.log_likelihood)(p, counts, \*[, eps])           | Log-likelihood of multinomial counts under distribution p.                |
| [`mix`](_autosummary/typola.estimators.html.md#typola.estimators.mix)(\*components)                              | Linear combination of estimators: `mix((0.7, laplace(1)), (0.3, mle()))`. |
| [`mle`](_autosummary/typola.estimators.html.md#typola.estimators.mle)()                                          | Raw relative frequencies.                                                 |
| [`normalize`](_autosummary/typola.estimators.html.md#typola.estimators.normalize)(counts)                              | Divide by the sum so the result sums to 1.                                |
| [`uniform`](_autosummary/typola.estimators.html.md#typola.estimators.uniform)()                                      | Ignore counts; always return the uniform distribution over the support.   |

### Classes

| [`Estimator`](_autosummary/typola.estimators.html.md#typola.estimators.Estimator)([name, params])   | Callable that maps count vectors to probability vectors.   |
|------------------------------------------------------------------------------|------------------------------------------------------------|

### *class* typola.estimators.Estimator(name='estimator', params=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Callable that maps count vectors to probability vectors.

Subclasses override `_estimate(counts_array)` to return a numpy
probability vector. The base class handles pandas-Series plumbing,
normalization checks, and the `describe()` / `__repr__` machinery.

### typola.estimators.dirichlet(prior='jeffreys')

Posterior mean under a Dirichlet prior.

The prior vector is the expected pseudocount for each category.
Posterior mean is `(alpha_i + n_i) / sum(alpha + n)`.

* **Parameters:**
  **prior** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`Sequence`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Sequence)[[`float`](https://docs.python.org/3/builtins/functions.html#float)] | [`float`](https://docs.python.org/3/builtins/functions.html#float)) – 
  - `"jeffreys"` (default) — all 0.5
  - `"uniform"` — all 1.0 (Laplace)
  - `"bayes_laplace"` — alias for `"uniform"`
  - a scalar — symmetric prior with that value
  - a sequence — per-category pseudocounts (length must match counts at call time)
* **Return type:**
  [`Estimator`](_autosummary/typola.estimators.base.html.md#typola.estimators.base.Estimator)

### typola.estimators.empirical_bayes(global_counts, `*`, strength=1.0)

Smooth local counts toward a global empirical distribution.

The prior is `(global_counts / sum) * strength`. Think of `strength`
as the total pseudocount mass pulled from the global view.

Typical use: smooth family-level counts toward the overall WALS
distribution for that parameter.

* **Parameters:**
  * **global_counts** (`ndarray` | `Series` | [`Sequence`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Sequence)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]) – Count vector to use as the prior shape. Must have the same length as
    the local counts when the estimator is called.
  * **strength** ([`float`](https://docs.python.org/3/builtins/functions.html#float)) – Total pseudocount mass for the prior. Higher → more shrinkage toward
    the global. 0 recovers MLE (but will fail on zero-count cells — use
    `laplace(1e-6)` or similar as fallback).
* **Return type:**
  [`Estimator`](_autosummary/typola.estimators.base.html.md#typola.estimators.base.Estimator)

### typola.estimators.held_out_score(estimator, counts_train, counts_test)

Fit an estimator on `counts_train` and score it on `counts_test`.

Returns a dict of metrics:

- `log_likelihood`  — higher is better
- `perplexity`      — exp(-log_likelihood / N_test); lower is better
- `kl_to_empirical` — KL(empirical_test || predicted); 0 is perfect
- `name`            — estimator’s reported name

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### typola.estimators.jeffreys()

Jeffreys prior: symmetric Dirichlet with alpha_i = 0.5 for all i.

* **Return type:**
  [`Estimator`](_autosummary/typola.estimators.base.html.md#typola.estimators.base.Estimator)

### typola.estimators.kl_divergence(p, q, `*`, eps=1e-12)

KL(p || q) between two probability vectors.

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### typola.estimators.laplace(alpha=1.0)

Add-alpha smoothing.

alpha=1      → classic Laplace / add-one
alpha=0.5    → Jeffreys prior (equivalent to `jeffreys()`)
alpha=0      → MLE (but prefer `mle()` for clarity)

* **Return type:**
  [`Estimator`](_autosummary/typola.estimators.base.html.md#typola.estimators.base.Estimator)

### typola.estimators.log_likelihood(p, counts, `*`, eps=1e-12)

Log-likelihood of multinomial counts under distribution p.

Returns `sum(counts[i] * log(p[i]))` ignoring the normalizing constant.
Useful for comparing two estimators on the same held-out counts.

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### typola.estimators.mix(\*components)

Linear combination of estimators: `mix((0.7, laplace(1)), (0.3, mle()))`.

* **Return type:**
  [`Estimator`](_autosummary/typola.estimators.base.html.md#typola.estimators.base.Estimator)

### typola.estimators.mle()

Raw relative frequencies. Zero probability for unobserved events.

* **Return type:**
  [`Estimator`](_autosummary/typola.estimators.base.html.md#typola.estimators.base.Estimator)

### typola.estimators.normalize(counts)

Divide by the sum so the result sums to 1. Raises if sum is 0.

* **Return type:**
  `ndarray` | `Series` | [`Sequence`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Sequence)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]

### typola.estimators.uniform()

Ignore counts; always return the uniform distribution over the support.

* **Return type:**
  [`Estimator`](_autosummary/typola.estimators.base.html.md#typola.estimators.base.Estimator)

### Modules

| [`base`](_autosummary/typola.estimators.base.html.md#module-typola.estimators.base)           | Estimator base class + evaluation utilities.   |
|-----------------------------------------------------------------------------------------------|------------------------------------------------|
| [`smoothing`](_autosummary/typola.estimators.smoothing.html.md#module-typola.estimators.smoothing) | Concrete count-to-probability estimators.      |


# _autosummary/typola.estimators.base.html.md

# typola.estimators.base

Estimator base class + evaluation utilities.

An estimator is just a callable `counts -> probabilities` with a name
and a params dict. Making it a small dataclass-like object (rather than
a bare function) lets us carry configuration, log runs reproducibly, and
build an evaluation harness that compares strategies.

### Functions

| [`held_out_score`](_autosummary/typola.estimators.base.html.md#typola.estimators.base.held_out_score)(estimator, counts_train, ...)   | Fit an estimator on `counts_train` and score it on `counts_test`.   |
|-------------------------------------------------------------------------------------------------|---------------------------------------------------------------------|
| [`kl_divergence`](_autosummary/typola.estimators.base.html.md#typola.estimators.base.kl_divergence)(p, q, \*[, eps])                 | KL(p || q) between two probability vectors.                         |
| [`log_likelihood`](_autosummary/typola.estimators.base.html.md#typola.estimators.base.log_likelihood)(p, counts, \*[, eps])           | Log-likelihood of multinomial counts under distribution p.          |
| [`normalize`](_autosummary/typola.estimators.base.html.md#typola.estimators.base.normalize)(counts)                              | Divide by the sum so the result sums to 1.                          |

### Classes

| [`Estimator`](_autosummary/typola.estimators.base.html.md#typola.estimators.base.Estimator)([name, params])   | Callable that maps count vectors to probability vectors.   |
|------------------------------------------------------------------------------|------------------------------------------------------------|

### *class* typola.estimators.base.Estimator(name='estimator', params=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Callable that maps count vectors to probability vectors.

Subclasses override `_estimate(counts_array)` to return a numpy
probability vector. The base class handles pandas-Series plumbing,
normalization checks, and the `describe()` / `__repr__` machinery.

### typola.estimators.base.held_out_score(estimator, counts_train, counts_test)

Fit an estimator on `counts_train` and score it on `counts_test`.

Returns a dict of metrics:

- `log_likelihood`  — higher is better
- `perplexity`      — exp(-log_likelihood / N_test); lower is better
- `kl_to_empirical` — KL(empirical_test || predicted); 0 is perfect
- `name`            — estimator’s reported name

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### typola.estimators.base.kl_divergence(p, q, `*`, eps=1e-12)

KL(p || q) between two probability vectors.

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### typola.estimators.base.log_likelihood(p, counts, `*`, eps=1e-12)

Log-likelihood of multinomial counts under distribution p.

Returns `sum(counts[i] * log(p[i]))` ignoring the normalizing constant.
Useful for comparing two estimators on the same held-out counts.

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### typola.estimators.base.normalize(counts)

Divide by the sum so the result sums to 1. Raises if sum is 0.

* **Return type:**
  `ndarray` | `Series` | [`Sequence`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Sequence)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]


# _autosummary/typola.estimators.smoothing.html.md

# typola.estimators.smoothing

Concrete count-to-probability estimators.

These implement the plug-and-play API described in `typola.estimators`.
Each public function is a **factory** that returns an Estimator instance.
Instances are callables `counts -> probabilities`.

## Numerical notes

- All estimators are total-preserving: the output sums to 1 up to floating
  point. The base class re-normalizes defensively, but implementations
  already return clean normalized output.
- For an all-zero count vector (e.g. a parameter with no observations in the
  conditioning group), MLE raises. All Bayesian/smoothing estimators
  fall back to the prior. Use `uniform()` explicitly if you want strict
  uniform fallback.

### Functions

| [`dirichlet`](_autosummary/typola.estimators.smoothing.html.md#typola.estimators.smoothing.dirichlet)([prior])                             | Posterior mean under a Dirichlet prior.                                   |
|-------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------|
| [`empirical_bayes`](_autosummary/typola.estimators.smoothing.html.md#typola.estimators.smoothing.empirical_bayes)(global_counts, \*[, strength]) | Smooth local counts toward a global empirical distribution.               |
| [`jeffreys`](_autosummary/typola.estimators.smoothing.html.md#typola.estimators.smoothing.jeffreys)()                                     | Jeffreys prior: symmetric Dirichlet with alpha_i = 0.5 for all i.         |
| [`laplace`](_autosummary/typola.estimators.smoothing.html.md#typola.estimators.smoothing.laplace)([alpha])                               | Add-alpha smoothing.                                                      |
| [`mix`](_autosummary/typola.estimators.smoothing.html.md#typola.estimators.smoothing.mix)(\*components)                              | Linear combination of estimators: `mix((0.7, laplace(1)), (0.3, mle()))`. |
| [`mle`](_autosummary/typola.estimators.smoothing.html.md#typola.estimators.smoothing.mle)()                                          | Raw relative frequencies.                                                 |
| [`uniform`](_autosummary/typola.estimators.smoothing.html.md#typola.estimators.smoothing.uniform)()                                      | Ignore counts; always return the uniform distribution over the support.   |

### typola.estimators.smoothing.dirichlet(prior='jeffreys')

Posterior mean under a Dirichlet prior.

The prior vector is the expected pseudocount for each category.
Posterior mean is `(alpha_i + n_i) / sum(alpha + n)`.

* **Parameters:**
  **prior** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`Sequence`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Sequence)[[`float`](https://docs.python.org/3/builtins/functions.html#float)] | [`float`](https://docs.python.org/3/builtins/functions.html#float)) – 
  - `"jeffreys"` (default) — all 0.5
  - `"uniform"` — all 1.0 (Laplace)
  - `"bayes_laplace"` — alias for `"uniform"`
  - a scalar — symmetric prior with that value
  - a sequence — per-category pseudocounts (length must match counts at call time)
* **Return type:**
  [`Estimator`](_autosummary/typola.estimators.base.html.md#typola.estimators.base.Estimator)

### typola.estimators.smoothing.empirical_bayes(global_counts, `*`, strength=1.0)

Smooth local counts toward a global empirical distribution.

The prior is `(global_counts / sum) * strength`. Think of `strength`
as the total pseudocount mass pulled from the global view.

Typical use: smooth family-level counts toward the overall WALS
distribution for that parameter.

* **Parameters:**
  * **global_counts** (`ndarray` | `Series` | [`Sequence`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Sequence)[[`float`](https://docs.python.org/3/builtins/functions.html#float)]) – Count vector to use as the prior shape. Must have the same length as
    the local counts when the estimator is called.
  * **strength** ([`float`](https://docs.python.org/3/builtins/functions.html#float)) – Total pseudocount mass for the prior. Higher → more shrinkage toward
    the global. 0 recovers MLE (but will fail on zero-count cells — use
    `laplace(1e-6)` or similar as fallback).
* **Return type:**
  [`Estimator`](_autosummary/typola.estimators.base.html.md#typola.estimators.base.Estimator)

### typola.estimators.smoothing.jeffreys()

Jeffreys prior: symmetric Dirichlet with alpha_i = 0.5 for all i.

* **Return type:**
  [`Estimator`](_autosummary/typola.estimators.base.html.md#typola.estimators.base.Estimator)

### typola.estimators.smoothing.laplace(alpha=1.0)

Add-alpha smoothing.

alpha=1      → classic Laplace / add-one
alpha=0.5    → Jeffreys prior (equivalent to `jeffreys()`)
alpha=0      → MLE (but prefer `mle()` for clarity)

* **Return type:**
  [`Estimator`](_autosummary/typola.estimators.base.html.md#typola.estimators.base.Estimator)

### typola.estimators.smoothing.mix(\*components)

Linear combination of estimators: `mix((0.7, laplace(1)), (0.3, mle()))`.

* **Return type:**
  [`Estimator`](_autosummary/typola.estimators.base.html.md#typola.estimators.base.Estimator)

### typola.estimators.smoothing.mle()

Raw relative frequencies. Zero probability for unobserved events.

* **Return type:**
  [`Estimator`](_autosummary/typola.estimators.base.html.md#typola.estimators.base.Estimator)

### typola.estimators.smoothing.uniform()

Ignore counts; always return the uniform distribution over the support.

* **Return type:**
  [`Estimator`](_autosummary/typola.estimators.base.html.md#typola.estimators.base.Estimator)


# _autosummary/typola.data_dir.html.md

# typola.data_dir

User-data directory resolution.

Follows XDG on Linux, Application Support on macOS, and %LOCALAPPDATA% on
Windows. The user can override with `TYPOLA_DATA_DIR`.

### Functions

| [`cache_dir`](_autosummary/typola.data_dir.html.md#typola.data_dir.cache_dir)()   | Subdirectory for downloaded source archives.                   |
|----------------------------------------------------------------|----------------------------------------------------------------|
| [`data_dir`](_autosummary/typola.data_dir.html.md#typola.data_dir.data_dir)()    | The root data directory for this package (created if missing). |

### typola.data_dir.cache_dir()

Subdirectory for downloaded source archives.

* **Return type:**
  [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)

### typola.data_dir.data_dir()

The root data directory for this package (created if missing).

* **Return type:**
  [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)


# _autosummary/typola.models.html.md

# typola.models

Probabilistic models over a `Typology`.

## Components

- `Distribution` — a single categorical distribution with counts, probabilities,
  support labels, entropy, and top-k methods.
- `Marginal`     — builds a `Distribution` for P(parameter value | condition),
  using a user-specified estimator.
- `Conditional`  — builds a CPT: for every value of a “given” parameter,
  a `Distribution` over a “target” parameter.

### Classes

| [`Conditional`](_autosummary/typola.models.html.md#typola.models.Conditional)(typology, target, given, \*[, ...])   | CPT for P(target | given), over languages of the typology.   |
|----------------------------------------------------------------------------------------------------|--------------------------------------------------------------|
| [`Distribution`](_autosummary/typola.models.html.md#typola.models.Distribution)(probabilities, counts[, ...])        | A categorical probability distribution with provenance.      |
| [`Marginal`](_autosummary/typola.models.html.md#typola.models.Marginal)(typology, parameter, \*[, ...])          | Build a `Distribution` over one parameter's values.          |

### *class* typola.models.Conditional(typology, target, given, `*`, condition=None, parameter_conditions=None, estimator=None, drop_missing=True)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

CPT for P(target | given), over languages of the typology.

Each row is a value of the `given` parameter; the row is a
`Distribution` over values of the `target` parameter, built from
the joint count table by applying the estimator row-wise.

The matrix form is also exposed as a DataFrame via `.as_matrix()`.

### Example

```pycon
>>> from typola import load, estimators
>>> from typola.models import Conditional
>>> wals = load("wals")
>>> cpt = Conditional(wals, target="83A", given="82A",
...                   estimator=estimators.laplace(0.5))
>>> cpt.as_matrix().head()         # rows = 82A codes, cols = 83A codes
>>> cpt.p_given("82A-1").top_k(3)  # distribution over 83A when 82A=82A-1
```

#### as_matrix()

CPT as a DataFrame (rows = given code, cols = target code).

* **Return type:**
  `DataFrame`

#### mutual_information(`*`, base=2.0)

Pointwise MI I(target; given) in bits.

Computed from the estimator-smoothed joint via row-normalized CPT and
the corresponding marginal over `given`. Useful for ranking which
parameter pairs actually co-vary.

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### p_given(given_value)

Distribution over target values given `given_value`.

* **Return type:**
  [`Distribution`](_autosummary/typola.models.distribution.html.md#typola.models.distribution.Distribution)

### *class* typola.models.Distribution(probabilities, counts, support_labels=None, estimator_name='', metadata=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A categorical probability distribution with provenance.

#### probabilities

Non-negative, sums to 1. Index labels the support (typically code IDs).

* **Type:**
  pd.Series

#### counts

Raw counts this distribution was built from; same index as probabilities.

* **Type:**
  pd.Series

#### support_labels

Human-readable name for each support element (e.g. “SVO”), same index.

* **Type:**
  pd.Series

#### estimator_name

The estimator used (“mle”, “laplace”, etc.); useful in comparisons.

* **Type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

#### metadata

Freeform: parameter id, condition, source, etc.

* **Type:**
  [*dict*](https://docs.python.org/3/builtins/stdtypes.html#dict)

#### entropy(`*`, base=2.0)

Shannon entropy of the probability vector (default: bits).

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### kl_divergence(other, `*`, eps=1e-12)

KL(self || other), requires compatible supports.

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### mode()

Return the label of the most probable support element.

#### normalized_entropy(`*`, base=2.0)

Entropy / log(K): 1 = uniform, 0 = point mass.

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### sample(n=1, rng=None)

Sample n outcomes from the distribution.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)

#### to_frame()

One row per support element with columns: name, count, probability.

* **Return type:**
  `DataFrame`

#### top_k(k=5)

Return the k most probable outcomes as a DataFrame.

* **Return type:**
  `DataFrame`

### *class* typola.models.Marginal(typology, parameter, `*`, condition=None, parameter_conditions=None, estimator=None, drop_missing=True)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Build a `Distribution` over one parameter’s values.

This is the entry point for `P(parameter value | condition)`. The
condition is any filter on language metadata columns (see
`Typology.filter_languages`). The count→probability strategy is
specified by `estimator`.

### Example

```pycon
>>> from typola import load, estimators
>>> from typola.models import Marginal
>>> wals = load("wals")
>>> dist = Marginal(
...     wals, "81A",
...     condition={"Family": "Austronesian"},
...     estimator=estimators.laplace(0.5),
... ).distribution
>>> dist.top_k(3)
```

### Modules

| [`conditional`](_autosummary/typola.models.conditional.html.md#module-typola.models.conditional)   | Conditional distribution: P(target parameter | given parameter).     |
|-------------------------------------------------------------------------------------------------|----------------------------------------------------------------------|
| [`distribution`](_autosummary/typola.models.distribution.html.md#module-typola.models.distribution) | A categorical distribution over a known support, with introspection. |
| [`marginal`](_autosummary/typola.models.marginal.html.md#module-typola.models.marginal)         | Marginal distribution over a parameter's support, under a condition. |


# _autosummary/typola.models.conditional.html.md

# typola.models.conditional

Conditional distribution: P(target parameter | given parameter).

### Classes

| [`Conditional`](_autosummary/typola.models.conditional.html.md#typola.models.conditional.Conditional)(typology, target, given, \*[, ...])   | CPT for P(target | given), over languages of the typology.   |
|----------------------------------------------------------------------------------------------------|--------------------------------------------------------------|

### *class* typola.models.conditional.Conditional(typology, target, given, `*`, condition=None, parameter_conditions=None, estimator=None, drop_missing=True)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

CPT for P(target | given), over languages of the typology.

Each row is a value of the `given` parameter; the row is a
`Distribution` over values of the `target` parameter, built from
the joint count table by applying the estimator row-wise.

The matrix form is also exposed as a DataFrame via `.as_matrix()`.

### Example

```pycon
>>> from typola import load, estimators
>>> from typola.models import Conditional
>>> wals = load("wals")
>>> cpt = Conditional(wals, target="83A", given="82A",
...                   estimator=estimators.laplace(0.5))
>>> cpt.as_matrix().head()         # rows = 82A codes, cols = 83A codes
>>> cpt.p_given("82A-1").top_k(3)  # distribution over 83A when 82A=82A-1
```

#### as_matrix()

CPT as a DataFrame (rows = given code, cols = target code).

* **Return type:**
  `DataFrame`

#### mutual_information(`*`, base=2.0)

Pointwise MI I(target; given) in bits.

Computed from the estimator-smoothed joint via row-normalized CPT and
the corresponding marginal over `given`. Useful for ranking which
parameter pairs actually co-vary.

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### p_given(given_value)

Distribution over target values given `given_value`.

* **Return type:**
  [`Distribution`](_autosummary/typola.models.distribution.html.md#typola.models.distribution.Distribution)


# _autosummary/typola.models.distribution.html.md

# typola.models.distribution

A categorical distribution over a known support, with introspection.

### Classes

| [`Distribution`](_autosummary/typola.models.distribution.html.md#typola.models.distribution.Distribution)(probabilities, counts[, ...])   | A categorical probability distribution with provenance.   |
|-----------------------------------------------------------------------------------------------|-----------------------------------------------------------|

### *class* typola.models.distribution.Distribution(probabilities, counts, support_labels=None, estimator_name='', metadata=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A categorical probability distribution with provenance.

#### probabilities

Non-negative, sums to 1. Index labels the support (typically code IDs).

* **Type:**
  pd.Series

#### counts

Raw counts this distribution was built from; same index as probabilities.

* **Type:**
  pd.Series

#### support_labels

Human-readable name for each support element (e.g. “SVO”), same index.

* **Type:**
  pd.Series

#### estimator_name

The estimator used (“mle”, “laplace”, etc.); useful in comparisons.

* **Type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

#### metadata

Freeform: parameter id, condition, source, etc.

* **Type:**
  [*dict*](https://docs.python.org/3/builtins/stdtypes.html#dict)

#### entropy(`*`, base=2.0)

Shannon entropy of the probability vector (default: bits).

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### kl_divergence(other, `*`, eps=1e-12)

KL(self || other), requires compatible supports.

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### mode()

Return the label of the most probable support element.

#### normalized_entropy(`*`, base=2.0)

Entropy / log(K): 1 = uniform, 0 = point mass.

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

#### sample(n=1, rng=None)

Sample n outcomes from the distribution.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)

#### to_frame()

One row per support element with columns: name, count, probability.

* **Return type:**
  `DataFrame`

#### top_k(k=5)

Return the k most probable outcomes as a DataFrame.

* **Return type:**
  `DataFrame`


# _autosummary/typola.models.marginal.html.md

# typola.models.marginal

Marginal distribution over a parameter’s support, under a condition.

### Classes

| [`Marginal`](_autosummary/typola.models.marginal.html.md#typola.models.marginal.Marginal)(typology, parameter, \*[, ...])   | Build a `Distribution` over one parameter's values.   |
|---------------------------------------------------------------------------------------------|-------------------------------------------------------|

### *class* typola.models.marginal.Marginal(typology, parameter, `*`, condition=None, parameter_conditions=None, estimator=None, drop_missing=True)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Build a `Distribution` over one parameter’s values.

This is the entry point for `P(parameter value | condition)`. The
condition is any filter on language metadata columns (see
`Typology.filter_languages`). The count→probability strategy is
specified by `estimator`.

### Example

```pycon
>>> from typola import load, estimators
>>> from typola.models import Marginal
>>> wals = load("wals")
>>> dist = Marginal(
...     wals, "81A",
...     condition={"Family": "Austronesian"},
...     estimator=estimators.laplace(0.5),
... ).distribution
>>> dist.top_k(3)
```


# _autosummary/typola.prep.html.md

# typola.prep

Data preparation: raw source → canonical `Typology`.

This subpackage is self-contained: you can use it without any of the
probabilistic modeling code. The output of `load(...)` is a plain
`Typology` (four pandas DataFrames) that can be analyzed with any
tool you like.

### Functions

| [`available_sources`](_autosummary/typola.prep.html.md#typola.prep.available_sources)()                                | List sources known to the registry.                                  |
|-----------------------------------------------------------------------------------------------------|----------------------------------------------------------------------|
| [`load`](_autosummary/typola.prep.html.md#typola.prep.load)(name_or_spec, \*[, local_path, ...])          | Load a typology by name.                                             |
| [`load_from_cldf_dir`](_autosummary/typola.prep.html.md#typola.prep.load_from_cldf_dir)(path, \*[, name, citation])     | Alias: load a typology from a local CLDF directory with no download. |
| [`read_cldf_structure_dataset`](_autosummary/typola.prep.html.md#typola.prep.read_cldf_structure_dataset)(path, \*[, name, ...]) | Load a CLDF StructureDataset directory into a `Typology`.            |

### Classes

| [`CountsStore`](_autosummary/typola.prep.html.md#typola.prep.CountsStore)(typology, \*[, condition, ...])       | Read-only mapping: parameter_id → count Series (for one typology).   |
|----------------------------------------------------------------------------------------------------|----------------------------------------------------------------------|
| [`Typology`](_autosummary/typola.prep.html.md#typola.prep.Typology)(name, languages, parameters, codes, ...) | A categorical typology dataset in canonical form.                    |
| [`TypologyStore`](_autosummary/typola.prep.html.md#typola.prep.TypologyStore)(\*[, local_paths])                  | Lazy read-only mapping from source name → Typology.                  |

### *class* typola.prep.CountsStore(typology, `*`, condition=None, drop_missing=True)

Bases: [`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), `Series`]

Read-only mapping: parameter_id → count Series (for one typology).

Useful when you want to iterate over all parameters, or feed counts into
a batch estimator comparison.

### *class* typola.prep.Typology(name, languages, parameters, codes, values, citation='', metadata=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A categorical typology dataset in canonical form.

#### name

Short identifier like `"wals"` or `"grambank"`.

* **Type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

#### languages

One row per language. Indexed by `Language_ID`. Expected columns include
`Name`, `Macroarea`, `Latitude`, `Longitude`, `Glottocode`, `Family`.

* **Type:**
  pd.DataFrame

#### parameters

One row per parameter (grammatical feature). Indexed by `Parameter_ID`.
Expected columns: `Name`, `Description`.

* **Type:**
  pd.DataFrame

#### codes

One row per possible value for a parameter. Indexed by `Code_ID`.
Expected columns: `Parameter_ID`, `Name`, `Description`, `Number`.

* **Type:**
  pd.DataFrame

#### values

Long-format observations: one row per (language, parameter) with the observed
value. Columns: `Language_ID`, `Parameter_ID`, `Value`, `Code_ID`, and any
source/comment columns.

* **Type:**
  pd.DataFrame

#### citation

A bibliographic citation string for the dataset.

* **Type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str), optional

#### metadata

Any additional metadata (CLDF metadata JSON, download info, etc.).

* **Type:**
  [*dict*](https://docs.python.org/3/builtins/stdtypes.html#dict), optional

#### code_labels(parameter)

Series mapping Code_ID → human-readable name for a parameter.

* **Return type:**
  `Series`

#### counts(parameter, `*`, condition=None, parameter_conditions=None, drop_missing=True)

Count languages by code for a parameter, optionally conditioned.

Returns a Series indexed by `Code_ID` (for parameters that use codes)
or by raw `Value` (when no codes are defined), with integer counts.
Codes present in the parameter’s code table but not observed are
included with count 0.

* **Parameters:**
  * **parameter** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Parameter ID or name (via `parameter_id`).
  * **condition** ([`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Filter on `languages` columns, see `filter_languages`.
  * **parameter_conditions** ([`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Filter to languages whose other-parameter values match, see
    `filter_languages`.
  * **drop_missing** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – If True, ignore rows with NaN / missing / “?” values (common in Grambank).
* **Return type:**
  `Series`

#### filter_languages(condition=None, `*`, parameter_conditions=None)

Return Language_IDs matching language-metadata AND parameter-value conditions.

* **Parameters:**
  * **condition** ([`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – 

    Filter on `languages` columns, `{column: value_or_iterable_or_callable}`:
    - scalar (str / int / bool) → exact match
    - list/tuple/set → membership
    - callable → predicate applied to the column value
  * **parameter_conditions** ([`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – 

    Filter to languages whose values for given parameters match.
    Keys are parameter IDs or names; values can be a single code ID,
    a Value, or an iterable of acceptable codes/values. Example:
    ```default
    parameter_conditions={"83A": "83A-2"}            # OV order
    parameter_conditions={"81A": ["81A-1", "81A-2"]} # SOV or SVO
    ```
  * **IDs.** (*An empty/None condition + empty parameter_conditions → all language*)
* **Return type:**
  `Index`

#### joint_counts(param_a, param_b, `*`, condition=None, parameter_conditions=None, drop_missing=True)

Co-occurrence count table for two parameters.

Rows = codes of `param_a`, columns = codes of `param_b`. Counts are
over languages that have non-missing values for both parameters.

* **Return type:**
  `DataFrame`

#### parameter_id(key)

Resolve a parameter by ID or by (case-insensitive) name prefix.

Raises KeyError if nothing matches.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### *property* parameter_names *: Series*

Series mapping Parameter_ID → Name.

#### values_for(parameter)

Return the values DataFrame filtered to a single parameter.

* **Return type:**
  `DataFrame`

### *class* typola.prep.TypologyStore(`*`, local_paths=None)

Bases: [`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Typology`](_autosummary/typola.prep.canonical.html.md#typola.prep.canonical.Typology)]

Lazy read-only mapping from source name → Typology.

Typologies are loaded on first access and cached in memory for the
lifetime of the store. Unknown names raise `KeyError` — register new
ones via `typola.sources.register_source(...)`.

### Example

```pycon
>>> ts = TypologyStore()
>>> sorted(ts)           # ['grambank', 'wals']
>>> ts['wals']           # → Typology (downloads on first call)
>>> 'wals' in ts
```

### typola.prep.available_sources()

List sources known to the registry.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### typola.prep.load(name_or_spec, `*`, local_path=None, download_if_missing=True, verbose=True)

Load a typology by name.

* **Parameters:**
  * **name_or_spec** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`SourceSpec`](_autosummary/typola.sources.base.html.md#typola.sources.base.SourceSpec)) – The registered name (e.g. `"wals"`) or a spec object.
  * **local_path** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – If given, skip download/cache and load from this directory instead.
    The path can point at the CLDF directory or any ancestor up to the
    dataset root.
  * **download_if_missing** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – If False and the source is not cached, raise instead of downloading.
* **Return type:**
  [`Typology`](_autosummary/typola.prep.canonical.html.md#typola.prep.canonical.Typology)

### typola.prep.load_from_cldf_dir(path, `*`, name=None, citation='')

Alias: load a typology from a local CLDF directory with no download.

* **Return type:**
  [`Typology`](_autosummary/typola.prep.canonical.html.md#typola.prep.canonical.Typology)

### typola.prep.read_cldf_structure_dataset(path, `*`, name=None, citation='')

Load a CLDF StructureDataset directory into a `Typology`.

* **Parameters:**
  * **path** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)) – Directory containing the CLDF `*.csv` files. If the path points to a
    parent directory (e.g. a repo root), we also try `<path>/cldf` and
    any nested `cldf` subdirectory found one level down.
  * **name** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Short identifier. Defaults to the directory name.
  * **citation** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Bibliographic citation string.
* **Return type:**
  [`Typology`](_autosummary/typola.prep.canonical.html.md#typola.prep.canonical.Typology)

### Modules

| [`canonical`](_autosummary/typola.prep.canonical.html.md#module-typola.prep.canonical)   | Canonical representation of a typology dataset.                  |
|-------------------------------------------------------------------------------------------|------------------------------------------------------------------|
| [`cldf`](_autosummary/typola.prep.cldf.html.md#module-typola.prep.cldf)             | Parse a CLDF StructureDataset directory into a `Typology`.       |
| [`loaders`](_autosummary/typola.prep.loaders.html.md#module-typola.prep.loaders)       | High-level `load()` function tying sources ↔ canonical typology. |
| [`stores`](_autosummary/typola.prep.stores.html.md#module-typola.prep.stores)         | dol-backed stores for convenient access to prepped data.         |


# _autosummary/typola.prep.canonical.html.md

# typola.prep.canonical

Canonical representation of a typology dataset.

A `Typology` is four pandas DataFrames plus a little metadata.
The four-table structure mirrors the CLDF StructureDataset spec, which is
the common ground between WALS, Grambank, APiCS, SAILS, and many others.

### Classes

| [`Typology`](_autosummary/typola.prep.canonical.html.md#typola.prep.canonical.Typology)(name, languages, parameters, codes, ...)   | A categorical typology dataset in canonical form.   |
|------------------------------------------------------------------------------------------------------|-----------------------------------------------------|

### *class* typola.prep.canonical.Typology(name, languages, parameters, codes, values, citation='', metadata=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A categorical typology dataset in canonical form.

#### name

Short identifier like `"wals"` or `"grambank"`.

* **Type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str)

#### languages

One row per language. Indexed by `Language_ID`. Expected columns include
`Name`, `Macroarea`, `Latitude`, `Longitude`, `Glottocode`, `Family`.

* **Type:**
  pd.DataFrame

#### parameters

One row per parameter (grammatical feature). Indexed by `Parameter_ID`.
Expected columns: `Name`, `Description`.

* **Type:**
  pd.DataFrame

#### codes

One row per possible value for a parameter. Indexed by `Code_ID`.
Expected columns: `Parameter_ID`, `Name`, `Description`, `Number`.

* **Type:**
  pd.DataFrame

#### values

Long-format observations: one row per (language, parameter) with the observed
value. Columns: `Language_ID`, `Parameter_ID`, `Value`, `Code_ID`, and any
source/comment columns.

* **Type:**
  pd.DataFrame

#### citation

A bibliographic citation string for the dataset.

* **Type:**
  [*str*](https://docs.python.org/3/builtins/stdtypes.html#str), optional

#### metadata

Any additional metadata (CLDF metadata JSON, download info, etc.).

* **Type:**
  [*dict*](https://docs.python.org/3/builtins/stdtypes.html#dict), optional

#### code_labels(parameter)

Series mapping Code_ID → human-readable name for a parameter.

* **Return type:**
  `Series`

#### counts(parameter, `*`, condition=None, parameter_conditions=None, drop_missing=True)

Count languages by code for a parameter, optionally conditioned.

Returns a Series indexed by `Code_ID` (for parameters that use codes)
or by raw `Value` (when no codes are defined), with integer counts.
Codes present in the parameter’s code table but not observed are
included with count 0.

* **Parameters:**
  * **parameter** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Parameter ID or name (via `parameter_id`).
  * **condition** ([`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Filter on `languages` columns, see `filter_languages`.
  * **parameter_conditions** ([`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Filter to languages whose other-parameter values match, see
    `filter_languages`.
  * **drop_missing** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – If True, ignore rows with NaN / missing / “?” values (common in Grambank).
* **Return type:**
  `Series`

#### filter_languages(condition=None, `*`, parameter_conditions=None)

Return Language_IDs matching language-metadata AND parameter-value conditions.

* **Parameters:**
  * **condition** ([`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – 

    Filter on `languages` columns, `{column: value_or_iterable_or_callable}`:
    - scalar (str / int / bool) → exact match
    - list/tuple/set → membership
    - callable → predicate applied to the column value
  * **parameter_conditions** ([`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – 

    Filter to languages whose values for given parameters match.
    Keys are parameter IDs or names; values can be a single code ID,
    a Value, or an iterable of acceptable codes/values. Example:
    ```default
    parameter_conditions={"83A": "83A-2"}            # OV order
    parameter_conditions={"81A": ["81A-1", "81A-2"]} # SOV or SVO
    ```
  * **IDs.** (*An empty/None condition + empty parameter_conditions → all language*)
* **Return type:**
  `Index`

#### joint_counts(param_a, param_b, `*`, condition=None, parameter_conditions=None, drop_missing=True)

Co-occurrence count table for two parameters.

Rows = codes of `param_a`, columns = codes of `param_b`. Counts are
over languages that have non-missing values for both parameters.

* **Return type:**
  `DataFrame`

#### parameter_id(key)

Resolve a parameter by ID or by (case-insensitive) name prefix.

Raises KeyError if nothing matches.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### *property* parameter_names *: Series*

Series mapping Parameter_ID → Name.

#### values_for(parameter)

Return the values DataFrame filtered to a single parameter.

* **Return type:**
  `DataFrame`


# _autosummary/typola.prep.cldf.html.md

# typola.prep.cldf

Parse a CLDF StructureDataset directory into a `Typology`.

CLDF (Cross-Linguistic Data Formats) is the common schema used by WALS,
Grambank, APiCS, SAILS, and many other typological databases. A
StructureDataset directory has these CSV tables:

- `languages.csv`   — one row per language
- `parameters.csv`  — one row per feature (parameter)
- `codes.csv`       — possible values per parameter
- `values.csv`      — long-format observations

This module is deliberately stdlib-and-pandas only (no `pycldf` dependency),
so it stays light and portable.

### Functions

| [`read_cldf_structure_dataset`](_autosummary/typola.prep.cldf.html.md#typola.prep.cldf.read_cldf_structure_dataset)(path, \*[, name, ...])   | Load a CLDF StructureDataset directory into a `Typology`.   |
|-------------------------------------------------------------------------------------------------------|-------------------------------------------------------------|

### typola.prep.cldf.read_cldf_structure_dataset(path, `*`, name=None, citation='')

Load a CLDF StructureDataset directory into a `Typology`.

* **Parameters:**
  * **path** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)) – Directory containing the CLDF `*.csv` files. If the path points to a
    parent directory (e.g. a repo root), we also try `<path>/cldf` and
    any nested `cldf` subdirectory found one level down.
  * **name** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Short identifier. Defaults to the directory name.
  * **citation** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Bibliographic citation string.
* **Return type:**
  [`Typology`](_autosummary/typola.prep.canonical.html.md#typola.prep.canonical.Typology)


# _autosummary/typola.prep.loaders.html.md

# typola.prep.loaders

High-level `load()` function tying sources ↔ canonical typology.

The data-prep layer never imports the probabilistic-model layer, so
you can use this module in isolation as a CLDF-to-pandas toolkit.

### Functions

| [`available_sources`](_autosummary/typola.prep.loaders.html.md#typola.prep.loaders.available_sources)()                            | List sources known to the registry.                                  |
|-------------------------------------------------------------------------------------------------|----------------------------------------------------------------------|
| [`load`](_autosummary/typola.prep.loaders.html.md#typola.prep.loaders.load)(name_or_spec, \*[, local_path, ...])      | Load a typology by name.                                             |
| [`load_from_cldf_dir`](_autosummary/typola.prep.loaders.html.md#typola.prep.loaders.load_from_cldf_dir)(path, \*[, name, citation]) | Alias: load a typology from a local CLDF directory with no download. |

### typola.prep.loaders.available_sources()

List sources known to the registry.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### typola.prep.loaders.load(name_or_spec, `*`, local_path=None, download_if_missing=True, verbose=True)

Load a typology by name.

* **Parameters:**
  * **name_or_spec** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`SourceSpec`](_autosummary/typola.sources.base.html.md#typola.sources.base.SourceSpec)) – The registered name (e.g. `"wals"`) or a spec object.
  * **local_path** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – If given, skip download/cache and load from this directory instead.
    The path can point at the CLDF directory or any ancestor up to the
    dataset root.
  * **download_if_missing** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – If False and the source is not cached, raise instead of downloading.
* **Return type:**
  [`Typology`](_autosummary/typola.prep.canonical.html.md#typola.prep.canonical.Typology)

### typola.prep.loaders.load_from_cldf_dir(path, `*`, name=None, citation='')

Alias: load a typology from a local CLDF directory with no download.

* **Return type:**
  [`Typology`](_autosummary/typola.prep.canonical.html.md#typola.prep.canonical.Typology)


# _autosummary/typola.prep.stores.html.md

# typola.prep.stores

dol-backed stores for convenient access to prepped data.

The `Typology` object already holds everything in memory, so these stores
are thin facades that give you a uniform mapping interface over typologies
and their derived artifacts. Useful when you want to compose typola with
other dol-based pipelines.

### Classes

| [`CountsStore`](_autosummary/typola.prep.stores.html.md#typola.prep.stores.CountsStore)(typology, \*[, condition, ...])   | Read-only mapping: parameter_id → count Series (for one typology).   |
|------------------------------------------------------------------------------------------------|----------------------------------------------------------------------|
| [`TypologyStore`](_autosummary/typola.prep.stores.html.md#typola.prep.stores.TypologyStore)(\*[, local_paths])              | Lazy read-only mapping from source name → Typology.                  |

### *class* typola.prep.stores.CountsStore(typology, `*`, condition=None, drop_missing=True)

Bases: [`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), `Series`]

Read-only mapping: parameter_id → count Series (for one typology).

Useful when you want to iterate over all parameters, or feed counts into
a batch estimator comparison.

### *class* typola.prep.stores.TypologyStore(`*`, local_paths=None)

Bases: [`Mapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Mapping)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Typology`](_autosummary/typola.prep.canonical.html.md#typola.prep.canonical.Typology)]

Lazy read-only mapping from source name → Typology.

Typologies are loaded on first access and cached in memory for the
lifetime of the store. Unknown names raise `KeyError` — register new
ones via `typola.sources.register_source(...)`.

### Example

```pycon
>>> ts = TypologyStore()
>>> sorted(ts)           # ['grambank', 'wals']
>>> ts['wals']           # → Typology (downloads on first call)
>>> 'wals' in ts
```


# ai-agents.html.md

# For AI agents

`typola` ships artifacts for coding agents alongside its code. This page lists
them, says where each lives in the repository, and points at the
machine-readable copies of this documentation.

## Skills

Skills are folders holding a `SKILL.md` (the [Agent Skills](https://agentskills.io) format): a description that tells an agent when to use it and a body with the procedure. Install one into your agent with `gh skill` (any host: `--agent claude-code`, `copilot`, `cursor`, `codex`, `gemini`), or use the copy bundled in the wheel.

### `typola-dev`

Typola-specific operational know-how — publishing new versions of typola to PyPI, refreshing or updating the Hugging Face Space (thorwhalen-typola.hf.space), the typola Dockerfile pin convention, and the CLDF source URL pattern in typola/sources/catalog.py. Use this skill whenever the user works inside the typola repository or asks about “publishing typola”, “updating typola space”, “rebuilding typola space”, “typola release”, “typola maintenance”, or “typola webapp”. For the wads CI auto-bump push-back / version-sync issue (which is universal to wads-managed repos, not typola-specific), see the wads-ci-fix skill. For HF Space deploys in general (not just typola), see the hf-space-deploy skill in hfdol.

```bash
gh skill install thorwhalen/typola typola-dev --agent claude-code
```

Source: [`skills/typola-dev`](https://github.com/thorwhalen/typola/tree/HEAD/skills/typola-dev).

## Instruction files

Files agents read before working in this repository.

- [`.claude/CLAUDE.md`](https://github.com/thorwhalen/typola/tree/HEAD/.claude/CLAUDE.md): read by Claude Code

## Machine-readable documentation

This site publishes the same documentation in forms that fit an agent’s context window:

- [`llms.txt`](https://thorwhalen.github.io/typola/llms.txt): an index of every page with a one-line description ([llms.txt](https://llmstxt.org) format)
- [`typola.md`](https://thorwhalen.github.io/typola/typola.md): the whole documentation as one Markdown file
- `<page>.html.md`: a rendered Markdown twin of every page, advertised from each page’s `<head>` with `<link rel="alternate" type="text/markdown">`
- [`objects.inv`](https://thorwhalen.github.io/typola/objects.inv): the Sphinx inventory: a symbol-to-URL index (`sphobjinv convert plain objects.inv -`)


# about-this-build.html.md

# About this build

This documentation was built on **2026-12-23 17:39 UTC** from commit 45c6f4e on branch main, for **typola 0.1.10** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.10) is behind the latest release on PyPI (0.1.11): `pip install typola` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 45c6f4e858c50893e513d11ccab605197fed886b |
| Branch              | main                                     |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/typola     |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/typola                                                             |
| Run          | 51396463644                                                                   |
| Ref          | refs/heads/main                                                               |
| Event commit | 45c6f4e858c50893e513d11ccab605197fed886b (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.32  |
| Sphinx   | 9.1.1   |
| docutils | 0.22.4  |
| Python   | 3.12.16 |

## Configuration as resolved

|               |                                         |
|---------------|-----------------------------------------|
| theme         | auto (Sphinx theme pydata_sphinx_theme) |
| accent        | #21579f                                 |
| api_generator | autosummary                             |
| ignore        | tests/, scrap/, examples/               |
| agent_outputs | true                                    |
| aggregates    | md                                      |
| ai_artifacts  | true                                    |

## Package on PyPI

Latest release: 0.1.11, newer than the documented version (0.1.10).

## Reproduce

```bash
git clone https://github.com/thorwhalen/typola && cd typola
git checkout 45c6f4e858c50893e513d11ccab605197fed886b
pip install "epythet==0.2.32"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).


