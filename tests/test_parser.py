import pytest
from src.pipeline.parser import parse_table

SAMPLE_HTML = """
<html><body>
<table>
  <thead>
    <tr><th>시간</th><th>발전량(kWh)</th><th>발전시간(h)</th></tr>
  </thead>
  <tbody>
    <tr><td>00:00</td><td>1,234.56</td><td>1.0</td></tr>
    <tr><td>01:00</td><td>0</td><td>0</td></tr>
  </tbody>
</table>
</body></html>
"""

EMPTY_HTML = "<html><body><p>데이터 없음</p></body></html>"

def test_parse_table_returns_rows():
    rows = parse_table(SAMPLE_HTML)
    assert len(rows) == 2
    assert rows[0]["시간"] == "00:00"
    assert rows[0]["발전량(kWh)"] == "1,234.56"
    assert rows[0]["발전시간(h)"] == "1.0"

def test_parse_table_empty_returns_empty_list():
    rows = parse_table(EMPTY_HTML)
    assert rows == []

def test_parse_table_strips_whitespace():
    html = """
    <table>
      <thead><tr><th> 시간 </th></tr></thead>
      <tbody><tr><td> 00:00 </td></tr></tbody>
    </table>
    """
    rows = parse_table(html)
    assert rows[0]["시간"] == "00:00"
