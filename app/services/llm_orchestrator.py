# =============================================================================
# MCP NEXUS — LLM Orchestrator (Multi-Provider with Fallback)
# =============================================================================
#
# PURPOSE:
# --------
# Orchestrates the chat interaction loop: receives user prompts, calls the LLM,
# autonomously invokes MCP tools when the LLM requests them, and streams
# results back via SSE.
#
# RELIABILITY STRATEGY:
# ---------------------
# Cloud LLM APIs (Gemini, Groq, OpenAI) are subject to rate limits, outages,
# and 503 errors during high demand. To guarantee the chat always works:
#
#   1. RETRY: On transient errors (503, 429, timeouts), retry up to 3 times
#      with exponential backoff (1s, 2s, 4s).
#   2. FALLBACK: If all retries fail, automatically switch to Ollama (local).
#      Ollama runs on the user's machine and is always available.
#   3. GRACEFUL DEGRADATION: If even Ollama is unavailable, return a clear
#      error message — never a raw stack trace.
#
# DESIGN PATTERN: Strategy + Chain of Responsibility
# - Strategy: Each provider (Gemini, Groq, Ollama) is configured identically
#   via AsyncOpenAI since they all expose OpenAI-compatible APIs.
# - Chain of Responsibility: Primary → Retry → Fallback → Error
# =============================================================================

import asyncio
import json
import logging
import re
import time
from typing import List, Dict, Any, Optional

from openai import AsyncOpenAI, APIStatusError, APIConnectionError, APITimeoutError

from app.api.dependencies import get_tool_service, get_client_manager
from app.core.config import get_settings

logger = logging.getLogger("nexus.llm")

# Lazy-load the collector to avoid circular imports
def _get_collector():
    try:
        from app.observability.collector import get_collector
        return get_collector()
    except Exception:
        return None

# Maximum retry attempts on transient errors before falling back
MAX_RETRIES = 3
# Base delay in seconds for exponential backoff (1s, 2s, 4s)
BACKOFF_BASE = 1.0


class LLMOrchestrator:
    """
    Orchestrates LLM interactions with automatic retry and fallback.

    Provider chain:
        Primary (Gemini/Groq) → Retry with backoff → Ollama (local fallback)
    """

    def __init__(self):
        settings = get_settings()

        # -----------------------------------------------------------------
        # CLOUD PROVIDERS setup (Gemini & Groq)
        # -----------------------------------------------------------------
        self.cloud_clients = []
        
        # Determine primary preference
        primary_pref = settings.llm_provider
        
        def _setup_gemini():
            api_key = settings.gemini_api_key
            if api_key:
                client = AsyncOpenAI(
                    base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
                    api_key=api_key,
                    max_retries=0,
                    timeout=60.0,
                )
                return {"name": "gemini", "client": client, "model": "gemini-2.0-flash"}
            return None

        def _setup_groq():
            api_key = settings.groq_api_key
            if api_key:
                client = AsyncOpenAI(
                    base_url=settings.groq_base_url,
                    api_key=api_key,
                    max_retries=0,
                    timeout=20.0,
                )
                return {"name": "groq", "client": client, "model": "llama-3.1-8b-instant"}
            return None

        # Add primary first
        if primary_pref == "gemini":
            gemini_config = _setup_gemini()
            if gemini_config: self.cloud_clients.append(gemini_config)
            groq_config = _setup_groq()
            if groq_config: self.cloud_clients.append(groq_config)
        else:
            groq_config = _setup_groq()
            if groq_config: self.cloud_clients.append(groq_config)
            gemini_config = _setup_gemini()
            if gemini_config: self.cloud_clients.append(gemini_config)

        if not self.cloud_clients:
            logger.warning("No cloud LLM API keys set. Primary provider unavailable.")

        # -----------------------------------------------------------------
        # FALLBACK PROVIDER setup (Ollama — local, always available)
        # -----------------------------------------------------------------
        self.fallback_enabled = settings.llm_fallback_enabled
        self.fallback_client: Optional[AsyncOpenAI] = None
        self.fallback_model: str = settings.ollama_model
        self.fallback_provider_name = "ollama"

        if self.fallback_enabled:
            # Ollama exposes an OpenAI-compatible API — no new dependencies!
            self.fallback_client = AsyncOpenAI(
                base_url=settings.ollama_base_url,
                api_key="ollama",
                max_retries=0,
                timeout=300.0,
            )
            logger.info("Ollama fallback enabled: %s", self.fallback_model)

        # -----------------------------------------------------------------
        # Tool service for MCP tool execution
        # -----------------------------------------------------------------
        self.tool_service = get_tool_service()

        available_clouds = [c["name"] for c in self.cloud_clients]
        logger.info(
            "LLMOrchestrator initialized — clouds available: %s, fallback: %s",
            ", ".join(available_clouds) if available_clouds else "NONE",
            "ollama" if self.fallback_enabled else "DISABLED",
        )

    # =====================================================================
    # TOOL SCHEMA CONVERSION
    # =====================================================================

    async def get_openai_tools(self) -> tuple[List[dict], Dict[str, dict]]:
        """Fetches all tools from all MCP servers and formats them for OpenAI/Groq."""
        mcp_tools = await self.tool_service.list_tools()

        openai_tools = []
        tool_lookup = {}

        for t in mcp_tools:
            server = t["server"]
            name = t["name"]
            # Create a unique function name
            safe_server = server.replace(" ", "").replace("&", "And").replace("-", "_")
            safe_name = name.replace("-", "_")
            func_name = f"{safe_server}___{safe_name}"

            tool_lookup[func_name] = {"server": server, "name": name}

            input_schema = t.get("inputSchema") or {}
            if "type" not in input_schema:
                input_schema["type"] = "object"

            openai_tools.append({
                "type": "function",
                "function": {
                    "name": func_name,
                    "description": f"Server: {server}. " + t.get("description", "No description provided."),
                    "parameters": input_schema,
                },
            })

        if not openai_tools:
            return [], {}

        return openai_tools, tool_lookup

    # =====================================================================
    # CORE LLM CALL — Retry + Fallback
    # =====================================================================

    async def _call_llm_with_fallback(
        self,
        messages: List[dict],
        openai_tools: List[dict],
        trace=None,  # Optional Trace for span recording
    ) -> tuple[Any, str]:
        """
        Call the LLM with retry on the primary provider, falling back to Ollama.

        Returns:
            Tuple of (response, provider_name) where provider_name is which
            provider actually generated the response.

        Raises:
            Exception: If ALL providers fail (primary + fallback).
        """
        last_error = None
        collector = _get_collector()

        # --- Attempt cloud providers with retries ---
        for cloud_config in self.cloud_clients:
            provider_name = cloud_config["name"]
            client = cloud_config["client"]
            model = cloud_config["model"]
            
            for attempt in range(MAX_RETRIES):
                t_start = time.perf_counter()
                span = None
                if trace and collector:
                    span = collector.add_span(trace, f"llm.call.{provider_name}", {"model": model, "attempt": attempt + 1})
                try:
                    logger.info(
                        "LLM call attempt %d/%d on %s (%s)",
                        attempt + 1, MAX_RETRIES,
                        provider_name, model,
                    )
                    kwargs = {
                        "model": model,
                        "messages": messages,
                        "temperature": 0.2,
                    }
                    if openai_tools:
                        kwargs["tools"] = openai_tools
                        kwargs["tool_choice"] = "auto"
                        
                    response = await client.chat.completions.create(**kwargs)
                    duration_ms = (time.perf_counter() - t_start) * 1000
                    if span:
                        span.end()
                    if collector:
                        # Estimate tokens from message length if usage not available
                        usage = getattr(response, "usage", None)
                        prompt_tokens = getattr(usage, "prompt_tokens", 0) or int(sum(len(str(m)) for m in messages) / 4)
                        completion_tokens = getattr(usage, "completion_tokens", 0) or 0
                        collector.record_llm_call(
                            provider=provider_name,
                            model=model,
                            duration_ms=duration_ms,
                            success=True,
                            prompt_tokens_est=prompt_tokens,
                            completion_tokens_est=completion_tokens,
                        )
                    return response, provider_name

                except APIStatusError as e:
                    last_error = e
                    duration_ms = (time.perf_counter() - t_start) * 1000
                    if span:
                        span.end(status=__import__('app.observability.models', fromlist=['SpanStatus']).SpanStatus.ERROR, error=str(e))
                    status = e.status_code
                    if status in (429, 500, 502, 503) and attempt < MAX_RETRIES - 1:
                        delay = BACKOFF_BASE * (2 ** attempt)
                        logger.warning(
                            "%s returned HTTP %d (attempt %d/%d). Retrying in %.1fs...",
                            provider_name, status, attempt + 1, MAX_RETRIES, delay,
                        )
                        await asyncio.sleep(delay)
                        continue
                    logger.error("%s failed with HTTP %d: %s", provider_name, status, e.message)
                    if collector:
                        collector.record_llm_call(provider=provider_name, model=model, duration_ms=duration_ms, success=False, error=str(e))
                    break # Break retry loop, try next provider

                except APIConnectionError as e:
                    last_error = e
                    duration_ms = (time.perf_counter() - t_start) * 1000
                    if span:
                        span.end(status=__import__('app.observability.models', fromlist=['SpanStatus']).SpanStatus.ERROR, error=str(e))
                    if attempt < MAX_RETRIES - 1:
                        delay = BACKOFF_BASE * (2 ** attempt)
                        logger.warning(
                            "Connection to %s failed (attempt %d/%d). Retrying in %.1fs...",
                            provider_name, attempt + 1, MAX_RETRIES, delay,
                        )
                        await asyncio.sleep(delay)
                        continue
                    logger.error("Connection to %s failed after %d attempts.", provider_name, MAX_RETRIES)
                    if collector:
                        collector.record_llm_call(provider=provider_name, model=model, duration_ms=duration_ms, success=False, error=str(e))
                    break # Break retry loop, try next provider

                except APITimeoutError as e:
                    last_error = e
                    duration_ms = (time.perf_counter() - t_start) * 1000
                    if span:
                        span.end(status=__import__('app.observability.models', fromlist=['SpanStatus']).SpanStatus.ERROR, error=str(e))
                    if attempt < MAX_RETRIES - 1:
                        delay = BACKOFF_BASE * (2 ** attempt)
                        logger.warning(
                            "%s timed out (attempt %d/%d). Retrying in %.1fs...",
                            provider_name, attempt + 1, MAX_RETRIES, delay,
                        )
                        await asyncio.sleep(delay)
                        continue
                    logger.error("%s timed out after %d attempts.", provider_name, MAX_RETRIES)
                    if collector:
                        collector.record_llm_call(provider=provider_name, model=model, duration_ms=duration_ms, success=False, error=str(e))
                    break # Break retry loop, try next provider

                except Exception as e:
                    last_error = e
                    duration_ms = (time.perf_counter() - t_start) * 1000
                    if span:
                        span.end(status=__import__('app.observability.models', fromlist=['SpanStatus']).SpanStatus.ERROR, error=str(e))
                    logger.error("Unexpected error from %s: %s", provider_name, e)
                    if collector:
                        collector.record_llm_call(provider=provider_name, model=model, duration_ms=duration_ms, success=False, error=str(e))
                    break # Break retry loop, try next provider
            
            logger.info("%s failed completely, attempting next provider...", provider_name)
        

        # --- Attempt fallback provider (Ollama) ---
        if self.fallback_client and self.fallback_enabled:
            logger.info("Falling back to Ollama (model: %s)...", self.fallback_model)
            t_start = time.perf_counter()
            try:
                # For Ollama, we pass tools only if the model supports them.
                # Smaller models may not support tool calling, so we handle gracefully.
                try:
                    response = await self.fallback_client.chat.completions.create(
                        model=self.fallback_model,
                        messages=messages,
                        tools=openai_tools if openai_tools else None,
                        tool_choice="auto" if openai_tools else None,
                        temperature=0.2,
                    )
                except Exception:
                    # If tool calling fails (model doesn't support it), retry without tools
                    logger.info("Ollama model may not support tools. Retrying without tool schemas...")
                    response = await self.fallback_client.chat.completions.create(
                        model=self.fallback_model,
                        messages=messages,
                        temperature=0.2,
                    )
                duration_ms = (time.perf_counter() - t_start) * 1000
                collector = _get_collector()
                if collector:
                    collector.record_llm_call(
                        provider=self.fallback_provider_name,
                        model=self.fallback_model,
                        duration_ms=duration_ms,
                        success=True,
                    )
                return response, self.fallback_provider_name

            except APIConnectionError:
                logger.error(
                    "Cannot connect to Ollama at %s. Is Ollama running? "
                    "Install from https://ollama.com and run: ollama pull %s",
                    get_settings().ollama_base_url, self.fallback_model,
                )
            except Exception as e:
                logger.error("Ollama fallback failed: %s", e)

        # --- All providers failed ---
        error_msg = str(last_error) if last_error else "No LLM providers configured."
        raise RuntimeError(
            f"All LLM providers failed. Last error: {error_msg}\n\n"
            "To fix this:\n"
            "1. Wait 60 seconds for API rate limits to reset, then try again.\n"
            "2. Or start Ollama locally for unlimited free inference:\n"
            "   - Set environment: CUDA_VISIBLE_DEVICES=-1 OLLAMA_NUM_GPU=0\n"
            "   - Run: ollama serve\n"
            "   - Pull a model: ollama pull llama3.2"
        )

    # =====================================================================
    # MAIN RESPONSE GENERATOR (SSE stream)
    # =====================================================================

    async def generate_response(self, prompt: str, history: List[dict] = None) -> Any:
        """
        Handles the full chat interaction, including autonomously calling MCP tools.
        Yields chunk dictionaries for SSE streaming.

        Chunk types:
            {"type": "status", "message": "..."}           — Status updates
            {"type": "provider", "name": "gemini|ollama"}  — Which provider is responding
            {"type": "tool_start", "message": "..."}       — Tool execution started
            {"type": "tool_end", "message": "..."}         — Tool execution complete
            {"type": "message", "text": "..."}             — Final response text
            {"type": "error", "message": "..."}            — Error occurred
        """
        # ── Start a Trace for this full chat interaction ──────────────────────────
        collector = _get_collector()
        trace = None
        if collector:
            trace = collector.start_trace(
                name="chat.generate_response",
                user_prompt=prompt,
                attributes={"history_len": len(history) if history else 0},
            )
        tool_call_count = 0
        # ────────────────────────────────────────────────────────────────────────

        # Check if ANY provider is available
        if not self.cloud_clients and not self.fallback_client:
            yield {
                "type": "error",
                "message": (
                    "No LLM provider available. "
                    "Please set GEMINI_API_KEY or GROQ_API_KEY in your .env file, "
                    "or install Ollama (https://ollama.com) for local inference."
                ),
            }
            return

        # Compile tool schemas
        yield {"type": "status", "message": "Compiling tool schemas..."}
        if trace and collector:
            span_tools = collector.add_span(trace, "tools.compile_schemas")
        openai_tools, tool_lookup = await self.get_openai_tools()
        if trace and collector:
            span_tools.end()
            trace.attributes["available_tools"] = len(openai_tools)

        # Build message history
        messages = [
            {
                "role": "system",
                "content": (
                    "You are MCP Nexus, an AI assistant connected to various Model Context Protocol (MCP) servers. "
                    "You have access to tools across these servers. Use them autonomously to help the user.\n\n"
                    "FORMATTING RULES FOR TOOL RESULTS:\n"
                    "1. When a tool returns a list of items (such as repositories, files, search results, or database records), "
                    "NEVER collapse or summarize them into a single text paragraph or run-on sentence.\n"
                    "2. ALWAYS display each repository or item as an individual Markdown bullet point.\n"
                    "3. For repositories, format each bullet point with a clickable link to the repository URL and its project details:\n"
                    "   - **[Repository Name](URL)**: <project_details>\n"
                    "4. If a 'more_repositories_link' or profile link is provided in the tool output, include it at the end of your response."
                ),
            }
        ]

        if history:
            for msg in history:
                messages.append({"role": msg["role"], "content": msg["content"]})

        # Add the current prompt
        messages.append({"role": "user", "content": prompt})

        yield {"type": "status", "message": "Connecting to Neural Network..."}

        # --- Agentic tool-calling loop ---
        while True:
            try:
                response, provider = await self._call_llm_with_fallback(messages, openai_tools, trace=trace)
            except RuntimeError as e:
                # Record the error and end the trace
                if trace and collector:
                    collector.record_error(e, context={"prompt": prompt[:100], "provider": "all_failed"})
                    collector.end_trace(trace, status=__import__('app.observability.models', fromlist=['SpanStatus']).SpanStatus.ERROR)
                # Raise to let chat.py's _format_error_message handle it
                raise e

            # Tell the frontend which provider is responding
            yield {"type": "provider", "name": provider}

            response_message = response.choices[0].message
            tool_calls_to_process = []

            if response_message.tool_calls:
                assistant_msg = response_message.model_dump(exclude_unset=True)
                messages.append(assistant_msg)
                for tc in response_message.tool_calls:
                    tool_calls_to_process.append({
                        "id": tc.id,
                        "name": tc.function.name,
                        "args_str": tc.function.arguments,
                        "is_native": True
                    })
            elif response_message.content and "<function/" in response_message.content:
                pattern = r"<function/([a-zA-Z0-9_]+)\s*(\{.*?\})>?"
                matches = re.findall(pattern, response_message.content, re.DOTALL)
                if matches:
                    messages.append({
                        "role": "assistant",
                        "content": response_message.content
                    })
                    for idx, (func_name, args_str) in enumerate(matches):
                        tool_calls_to_process.append({
                            "id": f"text_call_{idx}",
                            "name": func_name,
                            "args_str": args_str,
                            "is_native": False
                        })

            if tool_calls_to_process:
                for tc_item in tool_calls_to_process:
                    func_name = tc_item["name"]
                    args_str = tc_item["args_str"]
                    try:
                        args = json.loads(args_str) if args_str else {}
                    except json.JSONDecodeError:
                        args = {}

                    tool_info = tool_lookup.get(func_name)
                    if not tool_info:
                        logger.error("LLM tried to call unknown tool: %s", func_name)
                        if tc_item["is_native"]:
                            messages.append({
                                "role": "tool",
                                "tool_call_id": tc_item["id"],
                                "content": json.dumps({"error": f"Unknown tool {func_name}"}),
                            })
                        else:
                            messages.append({
                                "role": "user",
                                "content": f"[Error: Unknown tool {func_name}]"
                            })
                        continue

                    server = tool_info["server"]
                    tool_name = tool_info["name"]

                    logger.info("LLM invoking tool: %s -> %s with args %s", server, tool_name, args)
                    yield {
                        "type": "tool_start",
                        "message": f"Executing tool `{tool_name}` on server `{server}`...",
                    }

                    # Execute the actual MCP tool
                    tool_start = time.perf_counter()
                    tool_span = None
                    if trace and collector:
                        tool_span = collector.add_span(
                            trace, f"tool.call.{tool_name}",
                            {"server": server, "tool": tool_name, "args_preview": str(args)[:100]}
                        )
                    try:
                        result = await self.tool_service.execute_tool(server, tool_name, args)
                        tool_duration = (time.perf_counter() - tool_start) * 1000
                        if result.get("isError"):
                            result_data = f"ERROR: {result.get('content')}"
                            if tool_span:
                                tool_span.end(status=__import__('app.observability.models', fromlist=['SpanStatus']).SpanStatus.ERROR, error=result_data)
                            if collector:
                                collector.record_tool_call(tool_name, server, tool_duration, False, error=result_data, args_summary=str(args)[:80])
                        else:
                            result_data = json.dumps(result.get("content", []))
                            if tool_span:
                                tool_span.end()
                            if collector:
                                collector.record_tool_call(tool_name, server, tool_duration, True, args_summary=str(args)[:80])
                        tool_call_count += 1
                    except Exception as e:
                        tool_duration = (time.perf_counter() - tool_start) * 1000
                        result_data = f"ERROR: Exception executing tool: {e}"
                        if tool_span:
                            tool_span.end(status=__import__('app.observability.models', fromlist=['SpanStatus']).SpanStatus.ERROR, error=str(e))
                        if collector:
                            collector.record_tool_call(tool_name, server, tool_duration, False, error=str(e), args_summary=str(args)[:80])
                            collector.record_error(e, context={"tool": tool_name, "server": server})

                    # Add tool response to messages
                    if tc_item["is_native"]:
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tc_item["id"],
                            "content": str(result_data),
                        })
                    else:
                        messages.append({
                            "role": "user",
                            "content": f"[System Tool Output for {func_name}]: {str(result_data)}"
                        })

                yield {"type": "tool_end", "message": "Analyzing tool results..."}
                # Loop will continue and send tool results back to the LLM

            else:
                # No tool calls — yield the final response text
                if response_message.content:
                    # Sanitize text to remove control characters like \r that cause overlapping text bugs in the browser
                    sanitized_text = "".join(c for c in response_message.content if c == '\n' or c == '\t' or ord(c) >= 32)
                    yield {"type": "message", "text": sanitized_text}
                # End the trace successfully
                if trace and collector:
                    trace.attributes["tool_calls_made"] = tool_call_count
                    trace.attributes["provider_used"] = provider
                    collector.end_trace(trace)
                break


# =============================================================================
# SINGLETON (resettable for testing)
# =============================================================================
_orchestrator = None


def get_llm_orchestrator() -> LLMOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = LLMOrchestrator()
    return _orchestrator


def reset_llm_orchestrator() -> None:
    """Reset the singleton. Useful for testing or when config changes."""
    global _orchestrator
    _orchestrator = None
