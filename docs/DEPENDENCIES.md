# Optional dependencies and licensing

The installable skill contains workflow text, blank templates, and helper source.
No third-party Python packages, Bambu Studio binary, or vendor printer profiles
are distributed in the current package. Optional execution depends on the
actual environment and its separate software installations.

Direct development dependency versions and declared licenses read from local
installed distribution metadata on 2026-12-30:

| Package | Observed version | Declared license (summary) | Upstream |
| --- | --- | --- | --- |
| NumPy | 2.3.5 | BSD | [project](https://numpy.org/) |
| SciPy | 1.17.0 | BSD | [project](https://scipy.org/) |
| Matplotlib | 3.10.8 | Matplotlib license / PSF license classifier | [project](https://matplotlib.org/) |
| Pillow | 13.0.0 | MIT-CMU | [project](https://python-pillow.org/) |
| CadQuery | 2.7.0 | Apache 2.0 | [project](https://cadquery.readthedocs.io/) |
| PyYAML | 6.0.3 | MIT | [project](https://pyyaml.org/) |

This is an inventory of reported direct dependency licensing, not legal review,
transitive dependency audit, lockfile, vulnerability scan, or certification.
Distributions may contain additional licensed components. Refer to actual
distribution notices, upstream source and current terms before redistribution.
The repository's license covers its own reviewed source, not third-party
dependencies, printer presets, model assets or external documentation.
