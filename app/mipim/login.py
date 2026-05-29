import json
from urllib.parse import urljoin

from playwright.sync_api import sync_playwright
import httpx
from bs4 import BeautifulSoup

from . import email, password, login_url, cookies_file

class Login:
    def __init__(self):
        self.username = ""
        self.password = ""

    def get_input_value(self, soup: BeautifulSoup, name: str) -> str:
        tag = soup.find("input", {"name": name})
        if not tag:
            raise RuntimeError(f"Chybí input name={name}")
        return tag.get("value", "")

    def save_cookies(self, client: httpx.Client):
        cookies = []

        for cookie in client.cookies.jar:
            cookies.append({
                "name": cookie.name,
                "value": cookie.value,
                "domain": cookie.domain,
                "path": cookie.path,
            })

        cookies_file.write_text(json.dumps(cookies, indent=2), encoding="utf-8")


    def login(self):
        if not email or not password:
            self.login_via_playwright()
            return

        headers = {
            "User-Agent": "Mozilla/5.0",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }

        with httpx.Client(headers=headers, follow_redirects=True, timeout=30) as client:
            get_response = client.get(login_url)
            get_response.raise_for_status()

            soup = BeautifulSoup(get_response.text, "html.parser")

            form = soup.find("form")
            if not form:
                self.login_via_playwright()
                raise RuntimeError("Na strance jsem nenasel login formular")
                return

            action = form.get("action") or ""
            post_url = urljoin(str(get_response.url), action)

            payload = {
                "Username": email,
                "Password": password,
                "ReturnUrl": self.get_input_value(soup, "ReturnUrl"),
                "EventEditionId": self.get_input_value(soup, "EventEditionId"),
                "idsrv.xsrf": self.get_input_value(soup, "idsrv.xsrf"),
            }

            # post loginu

            post_headers = {
                **headers,
                "Content-Type": "application/x-www-form-urlencoded",
                "Origin": f"{get_response.url.scheme}://{get_response.url.host}",
                "Referer": str(get_response.url),
            }

            login_response = client.post(post_url, data=payload, headers=post_headers)
            login_response.raise_for_status()

            print("Status:", login_response.status_code)
            print("Final URL:", login_response.url)
            print("Content-Type:", login_response.headers.get("content-type"))

            html = login_response.text.lower()

            if "login" in html and "password" in html and "username" in html:
                print("vypada to ze jsi porad na login strance")

                self.login_via_playwright()
            else:
                print("Login pravdepodobne probehl")

            self.save_cookies(client)
            print("cookies hodnoty ulozeny")

    def login_via_playwright(self, reason: str = ""):
        print("\nLogin přes httpx selhal nebo nejsou dostupné přihlašovací údaje.")

        if reason:
            print(f"Důvod: {reason}")

        print("Otevřu browser. Přihlaš se ručně.")
        print("Až budeš přihlášený a budeš zpátky na MIPIM stránce/directory, vrať se do terminálu.")

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=False)
            context = browser.new_context()
            page = context.new_page()

            page.goto(login_url, wait_until="domcontentloaded")

            input("Po dokončení loginu zmáčkni ENTER...")

            html = page.content().lower()
            current_url = page.url.lower()

            still_login_page = (
                    "account/login" in current_url
                    or ("username" in html and "password" in html)
            )

            if still_login_page:
                browser.close()
                raise RuntimeError(
                    "Po ručním loginu to pořád vypadá jako login stránka. "
                    "Cookies neukládám."
                )

            self.save_playwright_cookies(context)

            print(f"Cookies z ručního loginu uloženy do: {cookies_file}")

            browser.close()

    def save_playwright_cookies(self, context):
        state = context.storage_state()
        cookies = []

        for cookie in state.get("cookies", []):
            cookies.append({
                "name": cookie["name"],
                "value": cookie["value"],
                "domain": cookie["domain"],
                "path": cookie["path"],
            })

        cookies_file.write_text(json.dumps(cookies, indent=2), encoding="utf-8")