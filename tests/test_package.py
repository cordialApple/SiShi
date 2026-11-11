from importlib import import_module
from importlib.metadata import version
from importlib.util import find_spec
from unittest import TestCase


class PackageTest(TestCase):
    def test_exposes_installed_version(self) -> None:
        self.assertIsNotNone(find_spec("sishi"))
        package = import_module("sishi")
        self.assertEqual(package.__version__, version("sishi"))
