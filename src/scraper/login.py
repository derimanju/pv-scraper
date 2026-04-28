from bs4 import BeautifulSoup
from playwright.async_api import async_playwright, BrowserContext, Page

LOGIN_URL = "https://pv.hyosung.com/SrMain/SM010.aspx"
LOGIN_SUCCESS_INDICATOR = "/SrMain/SM020.aspx"  # 로그인 후 리다이렉트 URL 패턴


def extract_viewstate_fields(html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    fields = {}
    for name in ["__VIEWSTATE", "__VIEWSTATEGENERATOR", "__EVENTVALIDATION"]:
        tag = soup.find("input", {"name": name})
        if tag is None:
            raise ValueError(f"VIEWSTATE field '{name}' not found in HTML")
        fields[name] = tag.get("value", "")
    return fields


async def login(username: str, password: str, headless: bool = True) -> tuple[object, BrowserContext]:
    playwright = await async_playwright().start()
    browser = await playwright.chromium.launch(headless=headless)
    context = await browser.new_context()
    page = await context.new_page()
    try:
        await page.goto(LOGIN_URL)
        html = await page.content()
        extract_viewstate_fields(html)  # verify page loaded correctly

        await page.fill("#Txt_1", username)
        await page.fill("#Txt_2", password)
        await page.click("#imageField")
        await page.wait_for_load_state("networkidle")

        if "/SrMain/SM010" in page.url:
            raise RuntimeError(f"Login failed for user '{username}': still on login page")

        await page.close()
        return playwright, context
    except Exception:
        await context.close()
        await browser.close()
        await playwright.stop()
        raise


def is_session_expired(page: Page) -> bool:
    return "/SrMain/SM010" in page.url
