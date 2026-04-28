from bs4 import BeautifulSoup


def parse_table(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")

    # 데이터 테이블 우선 탐색: g_table_st2 → th가 있는 첫 번째 테이블
    table = soup.find("table", class_="g_table_st2")
    if table is None:
        for t in soup.find_all("table"):
            if t.find("th"):
                table = t
                break
    if table is None:
        return []

    headers = [th.get_text(strip=True) for th in table.find_all("th")]
    if not headers:
        return []

    rows = []
    tbody = table.find("tbody") or table
    for tr in tbody.find_all("tr"):
        cells = [td.get_text(strip=True) for td in tr.find_all("td")]
        if not cells:
            continue
        row = dict(zip(headers, cells))
        rows.append(row)

    return rows
