
import os
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from fastmcp import FastMCP
from fastmcp.server.auth.providers.jwt import StaticTokenVerifier
from starlette.responses import JSONResponse

token = os.environ.get("MCP_TOKEN")

if not token:
    raise RuntimeError("MCP_TOKEN environment variable is required")

auth = StaticTokenVerifier(
    tokens={
        token: {
            "client_id": "local-exam",
            "scopes": ["read:alloschool"]
        }
    },
    required_scopes=["read:alloschool"]
)

mcp = FastMCP("LOCAL_EXAM", auth=auth)


@mcp.custom_route("/health", methods=["GET"])
async def health(request):
    return JSONResponse({
        "status": "ok",
        "service": "LOCAL_EXAM"
    })


@mcp.tool
def get_alloschool_lesson(url: str) -> dict:
    """Retrieve an accessible AlloSchool lesson."""

    parsed = urlparse(url)

    if parsed.scheme != "https" or not (
        parsed.hostname == "alloschool.com"
        or (parsed.hostname or "").endswith(".alloschool.com")
    ):
        return {"error": "Only HTTPS AlloSchool URLs are accepted."}

    try:
        response = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=20,
            allow_redirects=False
        )

        if 300 <= response.status_code < 400:
            return {"error": "The page redirected. Provide its final URL."}

        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        for element in soup([
            "script", "style", "nav", "footer",
            "header", "noscript", "iframe"
        ]):
            element.decompose()

        title = soup.title.get_text(" ", strip=True) if soup.title else ""

        headings = [
            h.get_text(" ", strip=True)
            for h in soup.find_all(["h1", "h2", "h3"])
            if h.get_text(strip=True)
        ]

        paragraphs = [
            p.get_text(" ", strip=True)
            for p in soup.find_all(["p", "li"])
            if p.get_text(strip=True)
        ]

        return {
            "status": "success",
            "source": url,
            "title": title,
            "headings": headings[:80],
            "content": "\n".join(paragraphs)[:12000]
        }

    except requests.RequestException as error:
        return {
            "status": "failed",
            "error": str(error)
        }


if __name__ == "__main__":
    mcp.run(
        transport="http",
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "10000"))
    )
