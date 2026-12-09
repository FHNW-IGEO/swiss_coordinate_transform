import pyproj
import pytest


def pytest_configure(config):
    # Enable PROJ network access for the grid downloads of the optional "proj" backends
    pyproj.network.set_network_enabled(True)
