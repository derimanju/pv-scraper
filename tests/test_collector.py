import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from src.scraper.collector import Collector, DataType

def test_data_type_urls():
    assert DataType.HOURLY.url == "https://pv.hyosung.com/SrStMng/SSM010.aspx"
    assert DataType.DAILY.url == "https://pv.hyosung.com/SrStMng/SSM030.aspx"
    assert DataType.MONTHLY.url == "https://pv.hyosung.com/SrStMng/SSM050.aspx"
    assert DataType.YEARLY.url == "https://pv.hyosung.com/SrStMng/SSM055.aspx"

@pytest.mark.asyncio
async def test_collect_returns_html():
    mock_page = AsyncMock()
    mock_page.url = "https://pv.hyosung.com/SrStMng/SSM010.aspx"
    mock_page.content = AsyncMock(return_value="<html><table></table></html>")
    mock_context = AsyncMock()
    mock_context.new_page = AsyncMock(return_value=mock_page)

    collector = Collector(context=mock_context, account_id="acc1")
    html = await collector.collect_page(DataType.HOURLY)
    assert "<html>" in html
