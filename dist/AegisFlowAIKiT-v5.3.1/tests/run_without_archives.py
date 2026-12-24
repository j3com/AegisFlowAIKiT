"""Run regression tests excluding the three archive scenarios. No downloads."""
from pathlib import Path
import os
import sys
import tempfile
import unittest

EXCLUDED = {"test_governance.Governance.test_customer_lifecycle",
            "test_shipping.Shipping.test_delivery_offline",
            "test_shipping.Shipping.test_reject_renamed_archive"}


def cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from cases(item)
        else:
            yield item


def main():
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0,str(root))
    with tempfile.TemporaryDirectory() as home:
        os.environ.update(CODEX_HOME=home, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                          GIT_CONFIG_COUNT="0", PYTHONDONTWRITEBYTECODE="1")
        tests = list(cases(unittest.defaultTestLoader.discover(str(root/"tests"))))
        if not EXCLUDED <= {case.id() for case in tests}:
            raise RuntimeError("检查发现结果与排除清单不一致")
        suite = unittest.TestSuite(case for case in tests if case.id() not in EXCLUDED)
        sys.stdout.write("Excluded " + ", ".join(sorted(EXCLUDED)) + "\n")
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        return int(not result.wasSuccessful() or bool(result.skipped))


if __name__ == "__main__":
    sys.exit(main())
