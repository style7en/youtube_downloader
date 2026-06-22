import pytest
from unittest.mock import patch


@pytest.fixture(autouse=True)
def _mock_has_node():
    with patch("downloader.has_node", return_value=True):
        yield