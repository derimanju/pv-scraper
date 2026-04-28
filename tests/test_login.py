import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from src.scraper.login import extract_viewstate_fields, login

def test_extract_viewstate_fields():
    html = """
    <input name="__VIEWSTATE" value="abc123" />
    <input name="__VIEWSTATEGENERATOR" value="5329A822" />
    <input name="__EVENTVALIDATION" value="xyz789" />
    """
    fields = extract_viewstate_fields(html)
    assert fields["__VIEWSTATE"] == "abc123"
    assert fields["__VIEWSTATEGENERATOR"] == "5329A822"
    assert fields["__EVENTVALIDATION"] == "xyz789"

def test_extract_viewstate_fields_missing_raises():
    html = "<html><body></body></html>"
    with pytest.raises(ValueError, match="VIEWSTATE"):
        extract_viewstate_fields(html)
