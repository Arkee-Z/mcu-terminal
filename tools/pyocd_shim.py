"""Run pyOCD with prettytable 3.19+ compatibility.

pyOCD 0.47.0 still assigns the deprecated string constants
``prettytable.HEADER`` / ``prettytable.NONE`` to ``hrules`` / ``vrules``.
prettytable 3.19 expects the new enum types and aborts with
"Invalid value for hrules. Must be HRuleStyle." (and the same for vrules).

This launcher remaps those two module attributes to the enum values before
importing pyOCD. It is a no-op on older prettytable versions. It never edits
installed packages.
"""
import sys

try:
    import prettytable as _pt

    if hasattr(_pt, "HRuleStyle"):
        _pt.HEADER = _pt.HRuleStyle.HEADER
    if hasattr(_pt, "VRuleStyle"):
        _pt.NONE = _pt.VRuleStyle.NONE
except Exception:
    # Import errors are reported normally when pyocd itself is imported.
    pass

try:
    from pyocd.__main__ import main
except ImportError:
    sys.stderr.write(
        "pyOCD is not installed for this Python. Install it with: "
        "python -m pip install pyocd\n"
    )
    sys.exit(1)

sys.argv[0] = "pyocd"
main()
