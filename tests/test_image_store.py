import os
import datetime
import numpy as np

from capture.image_store import ImageStore, sanitize, timestamp_name


def test_sanitize():
    assert sanitize("M42") == "M42"
    assert sanitize("NGC 224 / Andromeda") == "NGC_224___Andromeda"
    assert sanitize("  ") == "unnamed"
    assert sanitize(None) == "unnamed"
    assert sanitize("..") == "unnamed"


def test_timestamp_name():
    now = datetime.datetime(2026, 11, 11, 21, 4, 5, 123456)
    assert timestamp_name(now) == "2026-11-11_21-04-05-123"


def test_auto_and_manual_directories(tmp_path):
    store = ImageStore(str(tmp_path))
    frame = np.zeros((10, 10, 3), dtype=np.uint8)
    now = datetime.datetime(2026, 11, 11, 21, 4, 5, 123000)

    auto = store.save(frame, "M42", now)
    manual = store.save(frame, None, now)

    assert auto == os.path.join(str(tmp_path), "M42", "2026-11-11_21-04-05-123.png")
    assert manual == os.path.join(str(tmp_path), "manual", "2026-11-11_21-04-05-123.png")
    assert os.path.exists(auto) and os.path.exists(manual)


def test_collision_does_not_overwrite(tmp_path):
    store = ImageStore(str(tmp_path))
    frame = np.zeros((10, 10, 3), dtype=np.uint8)
    now = datetime.datetime(2026, 11, 11, 21, 4, 5, 123000)

    first = store.save(frame, "M42", now)
    second = store.save(frame, "M42", now)
    third = store.save(frame, "M42", now)

    assert first.endswith("2026-11-11_21-04-05-123.png")
    assert second.endswith("2026-11-11_21-04-05-123_1.png")
    assert third.endswith("2026-11-11_21-04-05-123_2.png")


def test_16bit_grayscale_saved(tmp_path):
    store = ImageStore(str(tmp_path))
    frame = np.full((8, 8), 1000, dtype=np.uint16)
    path = store.save(frame, "M13")
    import cv2
    loaded = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    assert loaded.dtype == np.uint16 and loaded[0, 0] == 1000


def test_details_follow_the_name_and_may_fail(tmp_path, monkeypatch, capsys):
    import json
    store = ImageStore(str(tmp_path))
    now = datetime.datetime(2026, 11, 11, 21, 4, 5, 123000)
    first = store.save(np.zeros((4, 4, 3), np.uint8), "M42", now, details={"gain": None})
    second = store.save(np.zeros((4, 4, 3), np.uint8), "M42", now, details={"gain": 2}, stack=np.zeros((4, 4), np.uint8))
    assert first.endswith("2026-11-11_21-04-05-123.png")
    assert json.loads(open(first[:-4] + ".json").read()) == {"gain": None}
    assert json.loads(open(second[:-4] + ".json").read()) == {"gain": 2}
    assert os.path.exists(second[:-4] + "_stack.png") and not os.path.exists(first[:-4] + "_stack.png")

    third = store.save(np.zeros((4, 4, 3), np.uint8), "M42", now, details={"bad": object()})
    assert os.path.exists(third) and "details" in capsys.readouterr().out
