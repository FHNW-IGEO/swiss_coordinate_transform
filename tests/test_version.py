"""The version is defined once per package; both must agree with the metadata."""

from importlib.metadata import PackageNotFoundError, version

import pytest

import swiss_coordinate_transform as sct
from swiss_coordinate_transform import pyreframe


def test_subpackage_version_matches():
    assert pyreframe.__version__ == sct.__version__


def test_installed_metadata_matches():
    try:
        installed = version("swiss_coordinate_transform")
    except PackageNotFoundError:
        pytest.skip("package not installed")
    assert installed == sct.__version__
