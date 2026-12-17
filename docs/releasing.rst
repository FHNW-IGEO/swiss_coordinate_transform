Releasing
=========

Releases are published to PyPI by the GitHub Actions workflow
``.github/workflows/publish.yml`` with *trusted publishing*: PyPI accepts
uploads from this workflow without an API token. The documentation is built by
Read the Docs.

One-time setup
--------------

**PyPI and TestPyPI.** Before the first release, register the workflow as a
*pending publisher* (account settings → *Publishing* → *Add a new pending
publisher*), once on https://pypi.org and once on https://test.pypi.org:

.. list-table::
   :header-rows: 1
   :widths: 30 35 35

   * - Field
     - PyPI
     - TestPyPI
   * - PyPI project name
     - ``swiss_coordinate_transform``
     - ``swiss_coordinate_transform``
   * - Owner
     - ``FHNW-IGEO``
     - ``FHNW-IGEO``
   * - Repository name
     - ``swiss_coordinate_transform``
     - ``swiss_coordinate_transform``
   * - Workflow name
     - ``publish.yml``
     - ``publish.yml``
   * - Environment name
     - ``pypi``
     - ``testpypi``

The project is created on the first upload.

**GitHub environments.** In the repository settings (*Environments*), create
the environments ``pypi`` and ``testpypi``. Adding required reviewers to
``pypi`` makes every PyPI upload wait for a manual approval.

**Read the Docs.** Import the repository on https://readthedocs.org with the
project slug ``swiss-coordinate-transform``, so that the documentation appears
at https://swiss-coordinate-transform.readthedocs.io (the URL used in the
README and the package metadata). The build is configured by
``.readthedocs.yaml``. Activate the version ``stable`` to have it follow the
latest release tag.

Release steps
-------------

1. **Version.** Set the new version in
   ``src/swiss_coordinate_transform/__init__.py`` and
   ``src/swiss_coordinate_transform/pyreframe/__init__.py`` (both
   ``__version__``; ``tests/test_version.py`` checks that they agree). The
   distribution metadata reads the version from the first file.
2. **Changelog.** Replace "(unreleased)" in :doc:`changelog` with the release
   date.
3. **Merge** the changes into ``main`` and check that the CI workflow passes.
4. **Dry run on TestPyPI.** Run the *Publish* workflow manually (*Actions* →
   *Publish* → *Run workflow*). It uploads to TestPyPI; check the result with

   .. code-block:: bash

      pip install --index-url https://test.pypi.org/simple/ \
          --extra-index-url https://pypi.org/simple/ swiss_coordinate_transform

   TestPyPI accepts each version only once. To repeat the dry run, use a
   pre-release version such as ``1.0.0rc1``.
5. **Release.** Create a GitHub release with the tag ``v<version>`` (e.g.
   ``v1.0.0``) on ``main``. Publishing the release starts the workflow, which
   runs the full CI workflow, checks that the tag matches the package version
   and uploads to PyPI. Nothing is uploaded unless CI passes; the TestPyPI dry
   run goes through the same checks.
