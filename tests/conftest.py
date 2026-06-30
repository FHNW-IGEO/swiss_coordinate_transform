import pyproj
import pytest


def pytest_configure(config):
    # Enable PROJ network access for grid downloads (needed for CHENyx06 / CHGeo2004)
    pyproj.network.set_network_enabled(True)
