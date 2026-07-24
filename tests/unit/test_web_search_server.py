# =============================================================================
# Unit Tests — Web Search & Live Intelligence MCP Server
# =============================================================================

import json
from unittest.mock import MagicMock, patch
import pytest

from app.mcp_servers.web_search_server import (
    search_web,
    search_news,
    get_wikipedia_summary,
    fetch_web_page_content
)

def test_search_web_empty():
    res = search_web("")
    assert "Error: Search query cannot be empty" in res

@patch("app.mcp_servers.web_search_server.DDGS")
def test_search_web_success(mock_ddgs_cls):
    mock_ddgs_instance = MagicMock()
    mock_ddgs_cls.return_value.__enter__.return_value = mock_ddgs_instance
    mock_ddgs_instance.text.return_value = [
        {"title": "Python 3.12 Release", "href": "https://python.org", "body": "Latest release of Python."}
    ]

    result_str = search_web("Python", limit="2")
    data = json.loads(result_str)

    assert data["query"] == "Python"
    assert data["count"] == 1
    assert data["results"][0]["title"] == "Python 3.12 Release"
    assert data["results"][0]["url"] == "https://python.org"

@patch("app.mcp_servers.web_search_server.httpx.Client")
def test_get_wikipedia_summary(mock_client_cls):
    mock_client = MagicMock()
    mock_client_cls.return_value.__enter__.return_value = mock_client
    
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "title": "Quantum Computing",
        "displaytitle": "Quantum Computing",
        "description": "Area of computer science",
        "extract": "Quantum computing is a rapidly-emerging technology.",
        "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Quantum_Computing"}}
    }
    mock_client.get.return_value = mock_resp

    result_str = get_wikipedia_summary("Quantum Computing")
    data = json.loads(result_str)

    assert data["title"] == "Quantum Computing"
    assert "Quantum computing is a rapidly-emerging technology." in data["extract"]

@patch("app.mcp_servers.web_search_server.httpx.Client")
def test_fetch_web_page_content(mock_client_cls):
    mock_client = MagicMock()
    mock_client_cls.return_value.__enter__.return_value = mock_client

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.text = "<html><head><title>Test Page</title></head><body><p>Hello World Content</p></body></html>"
    mock_client.get.return_value = mock_resp

    result_str = fetch_web_page_content("https://example.com")
    data = json.loads(result_str)

    assert data["title"] == "Test Page"
    assert "Hello World Content" in data["content"]
