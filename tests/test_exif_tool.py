import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image

import exif_tool


def make_image(path: Path):
    img = Image.new("RGB", (64, 48), "red")
    exif = Image.Exif()
    exif[0x010F] = "TestCam"
    exif[0x0110] = "Model X"
    exif[0x8825] = {
        1: "S", 2: (6.0, 12.0, 30.0),
        3: "E", 4: (106.0, 50.0, 0.0),
    }
    img.save(path, exif=exif)


def test_read_camera_and_gps(tmp_path):
    p = tmp_path / "a.jpg"
    make_image(p)
    meta = exif_tool.read_metadata(p)
    assert meta["exif"]["Make"] == "TestCam"
    assert meta["gps"]["latitude"] < 0  # Selatan
    assert abs(meta["gps"]["longitude"] - 106.833333) < 1e-4


def test_strip_removes_everything(tmp_path):
    p = tmp_path / "a.jpg"
    make_image(p)
    out = tmp_path / "clean.jpg"
    exif_tool.strip_metadata(p, out)
    meta = exif_tool.read_metadata(out)
    assert meta["exif"] == {}
    assert meta["gps"] is None
    assert Image.open(out).size == (64, 48)


def test_cli_read_missing_file():
    assert exif_tool.main(["read", "tidak_ada.jpg"]) == 1
