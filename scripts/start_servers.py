# =============================================================================
# MCP NEXUS — Server Runner Script
# =============================================================================
#
# PURPOSE:
# --------
# A utility script to launch all 5 demo MCP servers simultaneously.
# Uses subprocess.Popen to avoid multiprocessing pickling issues on Windows.
# =============================================================================

import argparse
import subprocess
import sys
import time
from pathlib import Path

# Add the project root to the Python path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import get_settings
from rich.console import Console

console = Console()

def main():
    parser = argparse.ArgumentParser(description="Start MCP Nexus Demo Servers")
    parser.add_argument(
        "--transport",
        choices=["sse"],
        default="sse",
        help="Transport type (currently only SSE is supported by this runner)"
    )
    args = parser.parse_args()

    settings = get_settings()

    # Define the core 5 servers as module paths and ports
    servers = [
        {"name": "Finance & Stock Market Intelligence", "module": "app.mcp_servers.finance_server", "port": settings.finance_server_port},
        {"name": "Weather & Geo", "module": "app.mcp_servers.weather_server", "port": settings.weather_server_port},
        {"name": "Database Analytics", "module": "app.mcp_servers.database_server", "port": settings.database_server_port},
        {"name": "GitHub Integration", "module": "app.mcp_servers.github_server", "port": settings.github_server_port},
        {"name": "Web Search & Intelligence", "module": "app.mcp_servers.web_search_server", "port": settings.web_search_server_port},
    ]

    console.print("[bold indigo]Starting MCP Nexus Production Servers...[/bold indigo]")
    
    processes = []
    
    # Clean up any lingering process on the target ports before starting
    for server in servers:
        try:
            port = server['port']
            cmd_kill = f'for /f "tokens=5" %a in (\'netstat -aon ^| findstr :{port}\') do if not "%a"=="0" taskkill /f /pid %a >nul 2>&1'
            subprocess.run(cmd_kill, shell=True)
        except Exception:
            pass

    time.sleep(0.5)

    # Start each server in its own subprocess using uvicorn directly
    for server in servers:
        cmd = [
            sys.executable,
            "-c",
            f"import uvicorn; from {server['module']} import mcp; app = mcp.sse_app(); uvicorn.run(app, host='127.0.0.1', port={server['port']}, access_log=False)"
        ]
        
        p = subprocess.Popen(cmd)
        processes.append((p, server))
        console.print(f"  [OK] [bold green]{server['name']}[/bold green] starting on http://127.0.0.1:{server['port']}")
        
    console.print("\n[bold yellow]Press Ctrl+C to stop all servers.[/bold yellow]\n")

    try:
        # Keep main thread alive
        while True:
            time.sleep(1)
            # Check if any process died unexpectedly
            for p, server in processes:
                if p.poll() is not None:
                    console.print(f"[bold red][!] Server {server['name']} (Port {server['port']}) stopped unexpectedly with code {p.returncode}.[/bold red]")
                    sys.exit(1)
    except KeyboardInterrupt:
        console.print("\n[bold yellow]Shutting down servers...[/bold yellow]")
        for p, server in processes:
            p.terminate()
            p.wait(timeout=2)
        console.print("[bold green]All servers stopped.[/bold green]")


if __name__ == "__main__":
    main()
