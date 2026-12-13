import pytest


@pytest.fixture
def sdk(tmp_path):
    root = tmp_path / "sdk"
    sdk = root / "mcuxsdk"
    (root / ".west").mkdir(parents=True)
    (root / ".west/config").write_text("[manifest]\npath = manifests\n")
    (root / "manifests").mkdir()
    (root / "manifests/west.yml").write_text("manifest: {}")
    (sdk / "cmake/extension").mkdir(parents=True)
    (sdk / "cmake/extension/mcux.cmake").touch()
    (sdk / "CMakeLists.txt").touch()
    (sdk / "MCUX_VERSION").write_text("CURRENT_YEAR=26\nVERSION_MAJOR=09\nVERSION_MINOR=00\n")
    return sdk
