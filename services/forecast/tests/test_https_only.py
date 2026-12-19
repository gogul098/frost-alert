"""The live and truth fetchers refuse anything but https, before any connection is made."""

import pytest
import truth_sources

from forecast import sources, truth


@pytest.mark.parametrize("url", ["http://api.open-meteo.com/v1/forecast", "file:///etc/passwd", "ftp://x/y", ""])
@pytest.mark.parametrize("fetch", [lambda u: sources._http_get(u, 1), truth._get, truth_sources._http_get])
def test_only_https_is_fetched(fetch, url, monkeypatch):
    def no_network(*args, **kwargs):
        raise AssertionError("opened a connection")

    monkeypatch.setattr("urllib.request.urlopen", no_network)
    with pytest.raises(ValueError, match="only https"):
        fetch(url)
