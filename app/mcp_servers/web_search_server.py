# =============================================================================
# MCP NEXUS — Web Search & Live Intelligence MCP Server
# =============================================================================
#
# PURPOSE:
# --------
# Real-time web search and live intelligence server.
# Enables AI agents to query live web search results, breaking news,
# Wikipedia encyclopedic data, and extract clean Markdown content from URLs.
# =============================================================================

import json
import httpx
from bs4 import BeautifulSoup
from ddgs import DDGS
from mcp.server.fastmcp import FastMCP

mcp = FastMCP(
    "WebSearch",
    instructions=(
        "A real-time Web Search and Live Intelligence server. "
        "Use this server to perform live web searches, fetch breaking news, "
        "read cleaned web page contents, and query Wikipedia summaries. "
        "When returning search results, ALWAYS format each result as a bullet point: "
        "- **[Title](URL)**: Snippet"
    ),
)

HEADERS = {
    "User-Agent": "MCP-Nexus-Bot/1.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0 Safari/537.36"
}


@mcp.tool()
def search_web(query: str, limit: str = "5") -> str:
    """
    Perform a live search on the web for up-to-date information.
    
    Args:
        query: The search keywords or query (e.g. 'latest AI news', 'FastAPI tutorial').
        limit: Number of search results to return (default 5, max 10).
    """
    if not query or not query.strip():
        return "Error: Search query cannot be empty."

    try:
        limit_int = max(1, min(int(limit), 10))
    except (ValueError, TypeError):
        limit_int = 5

    try:
        results = []
        with DDGS() as ddgs:
            ddg_results = ddgs.text(query.strip(), max_results=limit_int)
            for r in ddg_results:
                results.append({
                    "title": r.get("title", "No Title"),
                    "url": r.get("href") or r.get("link") or "",
                    "snippet": r.get("body") or r.get("snippet") or "No description available."
                })
                
        if not results:
            return f"No web search results found for '{query}'."

        return json.dumps({
            "query": query,
            "count": len(results),
            "results": results
        }, indent=2)
    except Exception as e:
        return f"Error performing web search: {str(e)}"


@mcp.tool()
def search_news(query: str, limit: str = "5") -> str:
    """
    Search for breaking news articles and current headlines.
    
    Args:
        query: News topic or query (e.g. 'tech market news', 'space exploration').
        limit: Number of news results to return (default 5, max 10).
    """
    if not query or not query.strip():
        return "Error: News query cannot be empty."

    try:
        limit_int = max(1, min(int(limit), 10))
    except (ValueError, TypeError):
        limit_int = 5

    try:
        news_list = []
        with DDGS() as ddgs:
            ddg_news = ddgs.news(query.strip(), max_results=limit_int)
            for item in ddg_news:
                news_list.append({
                    "title": item.get("title"),
                    "url": item.get("url") or item.get("link"),
                    "source": item.get("source", "Unknown Source"),
                    "published": item.get("date", "Recent"),
                    "snippet": item.get("body") or item.get("snippet", "No summary available.")
                })

        if not news_list:
            return f"No news articles found for '{query}'."

        return json.dumps({
            "query": query,
            "count": len(news_list),
            "news": news_list
        }, indent=2)
    except Exception as e:
        return f"Error fetching news: {str(e)}"


@mcp.tool()
def get_wikipedia_summary(topic: str) -> str:
    """
    Get instant encyclopedic summary and background for a topic from Wikipedia.
    
    Args:
        topic: The topic, concept, or person name (e.g., 'Quantum Computing', 'Albert Einstein').
    """
    if not topic or not topic.strip():
        return "Error: Topic cannot be empty."

    formatted_topic = topic.strip().replace(" ", "_")
    url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{formatted_topic}"

    wiki_headers = {
        "User-Agent": "MCPNexusBot/1.0 (https://github.com/henil0109; contact@mcpnexus.ai)"
    }

    try:
        with httpx.Client(headers=wiki_headers, timeout=10.0) as client:
            response = client.get(url)
            if response.status_code == 404:
                return f"Wikipedia page for '{topic}' was not found."
            response.raise_for_status()
            data = response.json()

            return json.dumps({
                "title": data.get("title"),
                "display_title": data.get("displaytitle"),
                "description": data.get("description", "No brief description"),
                "extract": data.get("extract"),
                "wikipedia_url": data.get("content_urls", {}).get("desktop", {}).get("page")
            }, indent=2)
    except Exception as e:
        return f"Error fetching Wikipedia summary: {str(e)}"


@mcp.tool()
def fetch_web_page_content(url: str) -> str:
    """
    Fetch and clean text/markdown content from any web page URL.
    
    Args:
        url: The full web page URL (e.g., 'https://en.wikipedia.org/wiki/Python_(programming_language)').
    """
    if not url or not url.strip():
        return "Error: URL cannot be empty."

    url_str = url.strip()
    if not url_str.startswith("http://") and not url_str.startswith("https://"):
        url_str = "https://" + url_str

    try:
        with httpx.Client(headers=HEADERS, timeout=12.0, follow_redirects=True) as client:
            response = client.get(url_str)
            if response.status_code != 200:
                return f"Error fetching URL '{url_str}': HTTP Status {response.status_code}"
            
            soup = BeautifulSoup(response.text, "html.parser")

            # Remove non-content elements
            for tag in soup(["script", "style", "nav", "footer", "header", "noscript", "svg", "form"]):
                tag.decompose()

            title = soup.title.string.strip() if soup.title and soup.title.string else "No Title"
            
            # Extract main text
            paragraphs = [p.get_text().strip() for p in soup.find_all(["p", "h1", "h2", "h3", "li"]) if p.get_text().strip()]
            main_text = "\n\n".join(paragraphs)

            if len(main_text) > 4000:
                main_text = main_text[:4000] + "\n\n... (Content truncated due to length)"

            return json.dumps({
                "title": title,
                "url": url_str,
                "content": main_text or "No readable paragraph content found."
            }, indent=2)
    except Exception as e:
        return f"Error reading web page '{url_str}': {str(e)}"


# =============================================================================
# RESOURCES & PROMPTS
# =============================================================================
@mcp.resource("search://guide/tips")
def search_guide_resource() -> str:
    """Read-only web search tips and boolean operator guide."""
    return json.dumps({
        "title": "Web Search Guide & Operators",
        "tips": [
            "Use exact quotes '...' for explicit phrase matching.",
            "Combine keywords with AND/OR for complex topics.",
            "Use site:domain.com to search specific websites.",
            "Use filetype:pdf to find official document reports."
        ]
    }, indent=2)


@mcp.prompt()
def web_research_brief(topic: str = "Artificial Intelligence") -> str:
    """Generate a structured web research report prompt."""
    return (
        f"Perform comprehensive web research on topic '{topic}'.\n"
        f"1. Search the web for latest articles and news.\n"
        f"2. Fetch Wikipedia background summary if available.\n"
        f"3. Synthesize findings into key bullet points with clickable markdown links."
    )


if __name__ == "__main__":
    mcp.run()
