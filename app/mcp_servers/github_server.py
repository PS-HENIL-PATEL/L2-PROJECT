# =============================================================================
# MCP NEXUS — GitHub MCP Server
# =============================================================================

import json
import os
import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP(
    "GitHub",
    instructions=(
        "A GitHub integration server for querying the public GitHub REST API. "
        "When returning lists of repositories to the user, ALWAYS format them as a Markdown bulleted list. "
        "For each repository, render a clickable Markdown link using its URL: [Repository Name](URL), "
        "followed by its project details. NEVER collapse repository lists into a single summary paragraph."
    ),
)

GITHUB_API_URL = "https://api.github.com"

def get_headers() -> dict:
    req_headers = {
        "Accept": "application/vnd.github.v3+json",
        "User-Agent": "MCP-Nexus-Bot"
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GITHUB_PAT")
    if token:
        req_headers["Authorization"] = f"Bearer {token}"
    return req_headers

def clean_username(raw: str) -> str:
    """Sanitize and extract clean GitHub username from user input."""
    if not raw:
        return ""
    raw = str(raw).strip()
    # Strip URL prefixes if provided
    for prefix in ["https://github.com/", "http://github.com/", "github.com/"]:
        if raw.lower().startswith(prefix):
            raw = raw[len(prefix):]
            break
    # Strip leading @ or slashes
    raw = raw.lstrip("@").strip("/")
    # If passed in format 'username/repo', take the user part
    if "/" in raw:
        raw = raw.split("/")[0]
    return raw.strip()

def clean_repo_name(raw: str) -> str:
    """Sanitize and extract 'owner/repo' format from user input."""
    if not raw:
        return ""
    raw = str(raw).strip()
    for prefix in ["https://github.com/", "http://github.com/", "github.com/"]:
        if raw.lower().startswith(prefix):
            raw = raw[len(prefix):]
            break
    raw = raw.lstrip("@").strip("/")
    parts = [p for p in raw.split("/") if p]
    if len(parts) >= 2:
        return f"{parts[0]}/{parts[1]}"
    return raw

def clean_description(desc: str) -> str:
    """Format repository description into a clean one-line summary."""
    if not desc:
        return ""
    one_liner = " ".join(str(desc).split())
    if len(one_liner) > 200:
        return one_liner[:197] + "..."
    return one_liner

def humanize_repo_name(repo_name: str) -> str:
    """Convert hyphenated or snake_case repo names into title case words."""
    if not repo_name:
        return ""
    name = str(repo_name).replace("-", " ").replace("_", " ")
    words = [w.capitalize() for w in name.split() if w]
    return " ".join(words)

import re

def build_project_summary(repo_name: str, desc: str, language: str) -> str:
    """
    Generate an informative project detail sentence describing what the project is
    and what technology it uses.
    """
    lang_str = language if (language and language != "Unknown") else None
    cleaned_desc = clean_description(desc)

    if cleaned_desc and cleaned_desc.lower() != "no description provided.":
        if lang_str:
            pattern = rf"\b{re.escape(lang_str)}\b"
            if not re.search(pattern, cleaned_desc, re.IGNORECASE):
                return f"{cleaned_desc} (Built using {lang_str})"
        return cleaned_desc

    # Synthesize descriptive title from repository name
    title_name = humanize_repo_name(repo_name)
    if lang_str:
        return f"{title_name} project built using {lang_str}."
    return f"{title_name} project."

@mcp.tool()
def search_github_repositories(query: str, limit: str = "10") -> str:
    """
    Search for open-source repositories on GitHub.
    
    Args:
        query: The search term (e.g., 'fastapi', 'machine learning').
        limit: The maximum number of results to return (default "10", max "30").
    """
    try:
        limit_int = max(1, min(int(limit), 30))
    except (ValueError, TypeError):
        limit_int = 10

    try:
        with httpx.Client(headers=get_headers(), timeout=10.0) as client:
            response = client.get(
                f"{GITHUB_API_URL}/search/repositories",
                params={"q": query, "per_page": limit_int}
            )
            if response.status_code in (403, 429):
                return "Error: GitHub API rate limit reached. Please try again later or configure GITHUB_TOKEN."
            response.raise_for_status()
            data = response.json()
            
            results = []
            for item in data.get("items", []):
                repo_name = item.get("name", "")
                raw_desc = item.get("description", "")
                tech_lang = item.get("language") or "Unknown"
                project_detail = build_project_summary(repo_name, raw_desc, tech_lang)

                results.append({
                    "name": repo_name,
                    "full_name": item.get("full_name"),
                    "url": item.get("html_url"),
                    "project_details": project_detail,
                    "technology": tech_lang
                })
            
            return json.dumps({
                "query": query,
                "total_count": data.get("total_count", 0),
                "count_returned": len(results),
                "results": results
            }, indent=2)
    except Exception as e:
        return f"Error searching GitHub: {str(e)}"

@mcp.tool()
def get_github_user(username: str) -> str:
    """
    Retrieve profile information for a GitHub user or organization.
    
    Args:
        username: The GitHub username or URL (e.g., 'torvalds', '@henil0109', 'https://github.com/henil0109').
    """
    cleaned_user = clean_username(username)
    if not cleaned_user:
        return "Error: Invalid username provided."

    try:
        with httpx.Client(headers=get_headers(), timeout=10.0) as client:
            response = client.get(f"{GITHUB_API_URL}/users/{cleaned_user}")
            if response.status_code == 404:
                return f"Error: User or Organization '{cleaned_user}' not found on GitHub."
            if response.status_code in (403, 429):
                return "Error: GitHub API rate limit reached. Please try again later or configure GITHUB_TOKEN."
            response.raise_for_status()
            
            data = response.json()
            user_info = {
                "login": data.get("login"),
                "name": data.get("name"),
                "profile_url": data.get("html_url"),
                "company": data.get("company"),
                "blog": data.get("blog"),
                "location": data.get("location"),
                "public_repos": data.get("public_repos", 0),
                "followers": data.get("followers", 0),
                "bio": clean_description(data.get("bio")) or "No bio provided.",
                "repositories_url": f"https://github.com/{data.get('login')}?tab=repositories"
            }
            return json.dumps(user_info, indent=2)
    except Exception as e:
        return f"Error fetching user: {str(e)}"

@mcp.tool()
def list_github_user_repos(username: str, limit: str = "15") -> str:
    """
    List public repositories for a specific GitHub user or organization.
    
    IMPORTANT FORMATTING INSTRUCTIONS FOR AI:
    Display each repository as an individual Markdown bullet point.
    Format:
    - **[Repository Name](Repository URL)**: project_details
    DO NOT summarize or join repository names into a single paragraph!
    If 'more_repositories_link' is present in the output JSON, append it at the bottom.
    
    Args:
        username: The GitHub username, handle, or URL (e.g., 'henil0109', '@henil0109', 'https://github.com/henil0109').
        limit: Maximum number of repositories to return (default 15, max 30).
    """
    cleaned_user = clean_username(username)
    if not cleaned_user:
        return "Error: Invalid username provided."

    try:
        limit_int = max(1, min(int(limit), 30))
    except (ValueError, TypeError):
        limit_int = 15

    try:
        with httpx.Client(headers=get_headers(), timeout=10.0) as client:
            # First fetch user info to know total public repos
            user_resp = client.get(f"{GITHUB_API_URL}/users/{cleaned_user}")
            total_public_repos = 0
            if user_resp.status_code == 200:
                total_public_repos = user_resp.json().get("public_repos", 0)
            elif user_resp.status_code == 404:
                return f"Error: User or Organization '{cleaned_user}' not found on GitHub."
            elif user_resp.status_code in (403, 429):
                return "Error: GitHub API rate limit reached. Please try again later or configure GITHUB_TOKEN."

            # Fetch user repositories
            response = client.get(
                f"{GITHUB_API_URL}/users/{cleaned_user}/repos",
                params={"per_page": limit_int, "sort": "updated"}
            )
            if response.status_code == 404:
                return f"Error: User or Organization '{cleaned_user}' not found on GitHub."
            if response.status_code in (403, 429):
                return "Error: GitHub API rate limit reached. Please try again later or configure GITHUB_TOKEN."
            response.raise_for_status()
            
            data = response.json()
            repos = []
            for item in data:
                repo_name = item.get("name", "")
                raw_desc = item.get("description", "")
                tech_lang = item.get("language") or "Unknown"
                project_detail = build_project_summary(repo_name, raw_desc, tech_lang)

                repos.append({
                    "name": repo_name,
                    "full_name": item.get("full_name"),
                    "url": item.get("html_url"),
                    "project_details": project_detail,
                    "technology": tech_lang,
                    "updated_at": item.get("updated_at")
                })
            
            github_repos_tab_url = f"https://github.com/{cleaned_user}?tab=repositories"
            
            result_dict = {
                "username": cleaned_user,
                "total_public_repos": total_public_repos or len(repos),
                "count_returned": len(repos),
                "github_profile_url": f"https://github.com/{cleaned_user}",
                "github_repos_url": github_repos_tab_url,
                "repositories": repos
            }

            if (total_public_repos and total_public_repos > len(repos)) or len(repos) >= limit_int:
                result_dict["more_repositories_link"] = f"For more repositories, visit: {github_repos_tab_url}"

            return json.dumps(result_dict, indent=2)
    except Exception as e:
        return f"Error fetching repositories for user: {str(e)}"

@mcp.tool()
def get_github_issue(repo: str, issue_number: int) -> str:
    """
    Read the contents of a specific issue from a GitHub repository.
    
    Args:
        repo: The full repository name or URL (e.g., 'tiangolo/fastapi', 'https://github.com/tiangolo/fastapi').
        issue_number: The number of the issue to fetch.
    """
    cleaned_repo = clean_repo_name(repo)
    if not cleaned_repo or "/" not in cleaned_repo:
        return "Error: Invalid repository format. Please specify 'owner/repo'."

    try:
        with httpx.Client(headers=get_headers(), timeout=10.0) as client:
            response = client.get(f"{GITHUB_API_URL}/repos/{cleaned_repo}/issues/{issue_number}")
            if response.status_code == 404:
                return f"Error: Issue #{issue_number} in repo '{cleaned_repo}' not found."
            if response.status_code in (403, 429):
                return "Error: GitHub API rate limit reached. Please try again later or configure GITHUB_TOKEN."
            response.raise_for_status()
            
            data = response.json()
            issue_info = {
                "title": data.get("title"),
                "state": data.get("state"),
                "author": data.get("user", {}).get("login"),
                "created_at": data.get("created_at"),
                "body": clean_description(data.get("body", "")[:2000]),
                "url": data.get("html_url")
            }
            return json.dumps(issue_info, indent=2)
    except Exception as e:
        return f"Error fetching issue: {str(e)}"

@mcp.tool()
def list_github_repo_contents(repo: str, path: str = "") -> str:
    """
    List all files and folders in a specific directory of a GitHub repository.
    
    Args:
        repo: The full repository name or URL (e.g., 'tiangolo/fastapi', 'https://github.com/tiangolo/fastapi').
        path: The directory path to list (e.g., 'docs/src'). Leave empty for root.
    """
    cleaned_repo = clean_repo_name(repo)
    if not cleaned_repo or "/" not in cleaned_repo:
        return "Error: Invalid repository format. Please specify 'owner/repo'."

    try:
        with httpx.Client(headers=get_headers(), timeout=10.0) as client:
            url = f"{GITHUB_API_URL}/repos/{cleaned_repo}/contents/{path}"
            response = client.get(url)
            if response.status_code == 404:
                return f"Error: Path '{path}' in repo '{cleaned_repo}' not found."
            if response.status_code in (403, 429):
                return "Error: GitHub API rate limit reached. Please try again later or configure GITHUB_TOKEN."
            response.raise_for_status()
            
            data = response.json()
            if not isinstance(data, list):
                return f"Error: Path '{path}' is a file, not a directory. Use read_github_file instead."
                
            contents = []
            for item in data:
                contents.append({
                    "name": item["name"],
                    "path": item["path"],
                    "type": item["type"],
                    "size": item["size"]
                })
            return json.dumps(contents, indent=2)
    except Exception as e:
        return f"Error listing repo contents: {str(e)}"

@mcp.tool()
def read_github_file(repo: str, file_path: str) -> str:
    """
    Read the raw contents of a specific file in a GitHub repository.
    
    Args:
        repo: The full repository name or URL (e.g., 'tiangolo/fastapi', 'https://github.com/tiangolo/fastapi').
        file_path: The exact path to the file (e.g., 'README.md' or 'src/main.py').
    """
    cleaned_repo = clean_repo_name(repo)
    if not cleaned_repo or "/" not in cleaned_repo:
        return "Error: Invalid repository format. Please specify 'owner/repo'."

    raw_headers = get_headers().copy()
    raw_headers["Accept"] = "application/vnd.github.v3.raw"
    try:
        with httpx.Client(headers=raw_headers, timeout=10.0) as client:
            url = f"{GITHUB_API_URL}/repos/{cleaned_repo}/contents/{file_path}"
            response = client.get(url)
            if response.status_code == 404:
                return f"Error: File '{file_path}' in repo '{cleaned_repo}' not found."
            if response.status_code in (403, 429):
                return "Error: GitHub API rate limit reached. Please try again later or configure GITHUB_TOKEN."
            response.raise_for_status()
            
            content = response.text
            if len(content) > 100000:
                content = content[:100000] + "\n\n... (File truncated due to size)"
                
            return content
    except Exception as e:
        return f"Error reading file: {str(e)}"

@mcp.resource("github://henil0109/profile")
def github_profile_resource() -> str:
    """Read-only developer profile context for henil0109."""
    return json.dumps({
        "username": "henil0109",
        "profile_url": "https://github.com/henil0109",
        "repositories_url": "https://github.com/henil0109?tab=repositories",
        "specialties": ["Python", "JavaScript", "PHP", "MCP Servers", "AI Agents"]
    }, indent=2)


@mcp.prompt()
def repo_analyzer(username: str) -> str:
    """
    A prompt that instructs the AI to analyze a user's repositories by reading their README files.
    
    Args:
        username: The GitHub username to analyze (e.g., 'henil0109').
    """
    cleaned_user = clean_username(username)
    return f"You are an expert GitHub Repository Analyst. The user wants a detailed overview of the repositories owned by '{cleaned_user}'.\n\n" \
           "Please follow this exact process:\n" \
           f"1. Use the `list_github_user_repos` tool to get a list of public repositories for '{cleaned_user}'.\n" \
           "2. For each repository found, use the `read_github_file` tool to read its `README.md` file.\n" \
           "3. If a repository doesn't have a README, just note the project details provided from the list.\n" \
           "4. Synthesize all this information into a beautifully formatted markdown report. Include a high-level overview of what the developer focuses on, followed by a breakdown of each repository and its purpose based on the README contents."


@mcp.prompt()
def code_review_assistant(repo_name: str) -> str:
    """Generate a structured code review prompt template."""
    return (
        f"You are a Senior Software Architect conducting a code review for repository '{repo_name}'.\n"
        f"1. Inspect key files and project structure.\n"
        f"2. Evaluate code quality, security standards, and performance.\n"
        f"3. Provide actionable recommendations."
    )
