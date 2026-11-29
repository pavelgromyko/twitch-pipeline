import os
import sys
from unittest.mock import MagicMock, patch

import requests

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import ingest_streams  # noqa: E402


def _ok():
    resp = MagicMock(status_code=200)
    resp.json.return_value = {"access_token": "token"}
    return resp


def test_succeeds_after_two_network_errors():
    errors = [requests.exceptions.ConnectionError("boom")] * 2
    with patch("ingest_streams.requests.post", side_effect=errors + [_ok()]) as post, \
         patch("ingest_streams.time.sleep"):
        assert ingest_streams.get_token() == "token"
        assert post.call_count == 3


def test_gives_up_after_three_attempts():
    with patch("ingest_streams.requests.post",
               side_effect=requests.exceptions.ConnectionError("boom")) as post, \
         patch("ingest_streams.time.sleep"):
        try:
            ingest_streams.get_token()
        except RuntimeError:
            assert post.call_count == 3
        else:
            raise AssertionError("expected RuntimeError")


def test_does_not_retry_on_401():
    bad = MagicMock(status_code=401)
    bad.raise_for_status.side_effect = requests.exceptions.HTTPError("401")
    with patch("ingest_streams.requests.post", return_value=bad) as post, \
         patch("ingest_streams.time.sleep"):
        try:
            ingest_streams.get_token()
        except requests.exceptions.HTTPError:
            assert post.call_count == 1
        else:
            raise AssertionError("expected HTTPError")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)