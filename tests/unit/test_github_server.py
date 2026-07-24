# =============================================================================
# Unit Tests — GitHub MCP Server
# =============================================================================

import json
from unittest.mock import MagicMock, patch
import pytest

from app.mcp_servers.github_server import (
    clean_username,
    clean_repo_name,
    clean_description,
    build_project_summary,
    list_github_user_repos,
    search_github_repositories,
    get_github_user
)

def test_clean_username():
    assert clean_username("henil0109") == "henil0109"
    assert clean_username("@henil0109") == "henil0109"
    assert clean_username("https://github.com/henil0109") == "henil0109"
    assert clean_username("http://github.com/henil0109/") == "henil0109"
    assert clean_username("github.com/henil0109") == "henil0109"
    assert clean_username("henil0109/some-repo") == "henil0109"
    assert clean_username("  @henil0109  ") == "henil0109"
    assert clean_username("") == ""

def test_clean_repo_name():
    assert clean_repo_name("torvalds/linux") == "torvalds/linux"
    assert clean_repo_name("https://github.com/torvalds/linux") == "torvalds/linux"
    assert clean_repo_name("@torvalds/linux") == "torvalds/linux"
    assert clean_repo_name("  https://github.com/torvalds/linux/  ") == "torvalds/linux"

def test_build_project_summary():
    # Synthesized from name & language when description is empty
    assert build_project_summary("KRISHNA-CAR-PARTS", "", "PHP") == "Krishna Car Parts project built using PHP."
    assert build_project_summary("HIREHUNT-JOB-PORTAL", None, "JavaScript") == "Hirehunt Job Portal project built using JavaScript."
    
    # Custom description with technology added
    assert build_project_summary("linux", "Linux kernel source tree", "C") == "Linux kernel source tree (Built using C)"
    assert build_project_summary("my-app", "Built using Python framework", "Python") == "Built using Python framework"

@patch("app.mcp_servers.github_server.httpx.Client")
def test_list_github_user_repos(mock_client_cls):
    mock_client = MagicMock()
    mock_client_cls.return_value.__enter__.return_value = mock_client

    # Mock user response
    mock_user_resp = MagicMock()
    mock_user_resp.status_code = 200
    mock_user_resp.json.return_value = {"login": "henil0109", "public_repos": 25}

    # Mock repos response
    mock_repos_resp = MagicMock()
    mock_repos_resp.status_code = 200
    mock_repos_resp.json.return_value = [
        {
            "name": "KRISHNA-CAR-PARTS",
            "full_name": "henil0109/KRISHNA-CAR-PARTS",
            "html_url": "https://github.com/henil0109/KRISHNA-CAR-PARTS",
            "description": "",
            "language": "PHP",
            "updated_at": "2026-07-01T00:00:00Z"
        }
    ]

    mock_client.get.side_effect = [mock_user_resp, mock_repos_resp]

    result_str = list_github_user_repos("@henil0109", limit="15")
    data = json.loads(result_str)

    assert data["username"] == "henil0109"
    assert data["total_public_repos"] == 25
    assert len(data["repositories"]) == 1
    assert data["repositories"][0]["name"] == "KRISHNA-CAR-PARTS"
    assert data["repositories"][0]["url"] == "https://github.com/henil0109/KRISHNA-CAR-PARTS"
    assert data["repositories"][0]["project_details"] == "Krishna Car Parts project built using PHP."
    assert data["repositories"][0]["technology"] == "PHP"
    assert "stars" not in data["repositories"][0]
    assert "more_repositories_link" in data
