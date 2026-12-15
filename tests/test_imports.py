import importlib
import pkgutil
import unittest

import baymaxxing


class ImportTest(unittest.TestCase):
    def test_every_module_imports(self):
        for info in pkgutil.walk_packages(baymaxxing.__path__, "baymaxxing."):
            with self.subTest(module=info.name):
                importlib.import_module(info.name)


if __name__ == "__main__":
    unittest.main()
