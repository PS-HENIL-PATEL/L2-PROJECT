"""
=============================================================================
MCP NEXUS — Finance & Stock Market Intelligence Server
=============================================================================
FastMCP server providing real-time financial market data:
- Live stock ticker quotes & 52-week ranges
- Cryptocurrency pricing & 24h market trends
- Foreign exchange currency conversions
- Financial news & market updates
- Investment compound interest calculator
=============================================================================
"""

import json
import logging
import math

import httpx
from ddgs import DDGS
from mcp.server.fastmcp import FastMCP

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("finance_server")

mcp = FastMCP(
    "FinanceMarket",
    instructions=(
        "A real-time Finance and Stock Market Intelligence server. "
        "Use this server to fetch live stock ticker quotes, cryptocurrency rates, "
        "perform currency conversions, retrieve financial market news, "
        "and calculate investment compound interest growth. "
        "Always format stock and crypto results clearly with symbols and prices."
    ),
)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0 Safari/537.36"
}


# =============================================================================
# TOOL 1: Stock Market Quote
# =============================================================================
@mcp.tool()
def get_stock_quote(symbol: str) -> str:
    """
    Fetch real-time stock market quote for a given ticker symbol.

    Args:
        symbol: The stock ticker symbol (e.g. 'AAPL', 'NVDA', 'TSLA', 'MSFT', 'GOOGL', 'AMZN', 'INFY').
    """
    if not symbol or not symbol.strip():
        return "Error: Stock ticker symbol cannot be empty."

    clean_symbol = symbol.strip().upper()
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{clean_symbol}"

    try:
        with httpx.Client(timeout=10.0, headers=HEADERS) as client:
            resp = client.get(url)
            if resp.status_code != 200:
                return f"Error: Unable to fetch quote for symbol '{clean_symbol}' (HTTP {resp.status_code})."

            data = resp.json()
            results = data.get("chart", {}).get("result", [])
            if not results:
                return f"Error: No market data found for ticker symbol '{clean_symbol}'."

            meta = results[0].get("meta", {})
            company_name = meta.get("longName") or meta.get("shortName") or clean_symbol
            currency = meta.get("currency", "USD")
            current_price = meta.get("regularMarketPrice")
            prev_close = meta.get("chartPreviousClose") or meta.get("previousClose")
            day_high = meta.get("regularMarketDayHigh")
            day_low = meta.get("regularMarketDayLow")
            high_52w = meta.get("fiftyTwoWeekHigh")
            low_52w = meta.get("fiftyTwoWeekLow")
            volume = meta.get("regularMarketVolume")
            exchange = meta.get("fullExchangeName") or meta.get("exchangeName", "")

            # Calculate price change
            change_str = "N/A"
            if current_price is not None and prev_close is not None and prev_close > 0:
                diff = current_price - prev_close
                pct = (diff / prev_close) * 100
                sign = "+" if diff >= 0 else ""
                change_str = f"{sign}{diff:.2f} ({sign}{pct:.2f}%)"

            output = {
                "symbol": clean_symbol,
                "company": company_name,
                "price": current_price,
                "currency": currency,
                "change": change_str,
                "previous_close": prev_close,
                "day_high": day_high,
                "day_low": day_low,
                "52_week_high": high_52w,
                "52_week_low": low_52w,
                "volume": f"{volume:,}" if volume else "N/A",
                "exchange": exchange,
            }
            return json.dumps(output, indent=2)

    except Exception as e:
        logger.error("Error fetching stock quote for %s: %s", clean_symbol, e)
        return f"Error fetching stock quote: {str(e)}"


# =============================================================================
# TOOL 2: Cryptocurrency Pricing
# =============================================================================
@mcp.tool()
def get_crypto_price(coin: str = "bitcoin", currency: str = "usd") -> str:
    """
    Fetch live cryptocurrency prices and 24-hour market trend metrics.

    Args:
        coin: Coin name or identifier (e.g. 'bitcoin', 'ethereum', 'solana', 'dogecoin', 'cardano').
        currency: Target currency code (e.g. 'usd', 'eur', 'inr', 'gbp').
    """
    clean_coin = coin.strip().lower()
    clean_curr = currency.strip().lower()
    url = f"https://api.coingecko.com/api/v3/simple/price?ids={clean_coin}&vs_currencies={clean_curr}&include_24hr_change=true"

    try:
        with httpx.Client(timeout=10.0, headers=HEADERS) as client:
            resp = client.get(url)
            if resp.status_code != 200:
                return f"Error: Unable to fetch crypto data for '{clean_coin}' (HTTP {resp.status_code})."

            data = resp.json()
            if clean_coin not in data:
                return f"Error: Cryptocurrency '{clean_coin}' not found. Try 'bitcoin', 'ethereum', 'solana'."

            coin_data = data[clean_coin]
            price = coin_data.get(clean_curr)
            change_24h = coin_data.get(f"{clean_curr}_24h_change")

            output = {
                "coin": clean_coin.capitalize(),
                "price": price,
                "currency": clean_curr.upper(),
                "24h_change_pct": f"{change_24h:+.2f}%" if change_24h is not None else "N/A",
            }
            return json.dumps(output, indent=2)

    except Exception as e:
        logger.error("Error fetching crypto price for %s: %s", clean_coin, e)
        return f"Error fetching crypto price: {str(e)}"


# =============================================================================
# TOOL 3: Foreign Exchange Currency Conversion
# =============================================================================
@mcp.tool()
def convert_currency(amount: str = "100", from_currency: str = "USD", to_currency: str = "INR") -> str:
    """
    Convert an amount from one fiat currency to another using live exchange rates.

    Args:
        amount: Numeric amount to convert (e.g. '100', '50.5').
        from_currency: Source 3-letter currency code (e.g. 'USD', 'EUR', 'GBP', 'INR', 'JPY').
        to_currency: Target 3-letter currency code (e.g. 'INR', 'EUR', 'USD', 'CAD', 'AUD').
    """
    try:
        amount_num = float(amount)
        if amount_num <= 0:
            return "Error: Amount must be greater than zero."
    except ValueError:
        return "Error: Invalid numeric amount provided."

    base_curr = from_currency.strip().upper()
    target_curr = to_currency.strip().upper()
    url = f"https://open.er-api.com/v6/latest/{base_curr}"

    try:
        with httpx.Client(timeout=10.0, headers=HEADERS) as client:
            resp = client.get(url)
            if resp.status_code != 200:
                return f"Error: Unable to fetch exchange rates for '{base_curr}'."

            data = resp.json()
            rates = data.get("rates", {})
            if target_curr not in rates:
                return f"Error: Target currency '{target_curr}' not supported."

            rate = rates[target_curr]
            converted_amount = amount_num * rate

            output = {
                "amount": amount_num,
                "from_currency": base_curr,
                "to_currency": target_curr,
                "exchange_rate": round(rate, 4),
                "converted_amount": round(converted_amount, 2),
            }
            return json.dumps(output, indent=2)

    except Exception as e:
        logger.error("Error converting currency: %s", e)
        return f"Error converting currency: {str(e)}"


# =============================================================================
# TOOL 4: Financial & Market News
# =============================================================================
@mcp.tool()
def get_financial_news(topic: str = "stock market", limit: str = "5") -> str:
    """
    Fetch breaking news articles and updates about stocks, finance, and global markets.

    Args:
        topic: Keywords for market news (e.g. 'stock market', 'Tech stocks', 'Fed interest rates', 'Crypto').
        limit: Number of news items to fetch (default 5, max 10).
    """
    try:
        limit_int = max(1, min(int(limit), 10))
    except (ValueError, TypeError):
        limit_int = 5

    try:
        results = []
        search_query = f"{topic.strip()} finance stock market news"
        with DDGS() as ddgs:
            news_results = ddgs.news(search_query, max_results=limit_int)
            for item in news_results:
                results.append({
                    "title": item.get("title", "No Title"),
                    "url": item.get("url") or item.get("link") or "",
                    "source": item.get("source", "Market News"),
                    "published": item.get("date", "Recent"),
                    "snippet": item.get("body") or item.get("snippet") or "",
                })

        output = {
            "topic": topic.strip(),
            "count": len(results),
            "news": results,
        }
        return json.dumps(output, indent=2)

    except Exception as e:
        logger.error("Error fetching financial news for %s: %s", topic, e)
        return f"Error fetching financial news: {str(e)}"


# =============================================================================
# TOOL 5: Compound Interest & Investment Growth Calculator
# =============================================================================
@mcp.tool()
def calculate_investment_growth(
    principal: str = "10000",
    annual_rate_pct: str = "8.5",
    years: str = "10",
    compounds_per_year: str = "12",
) -> str:
    """
    Calculate investment growth and compound interest over time.

    Args:
        principal: Initial investment amount (e.g. '10000').
        annual_rate_pct: Annual interest rate in percentage (e.g. '8.5' for 8.5%).
        years: Investment duration in years (e.g. '10').
        compounds_per_year: Number of times interest compounds per year (e.g. '12' for monthly, '1' for annually).
    """
    try:
        p = float(principal)
        r = float(annual_rate_pct) / 100.0
        t = float(years)
        n = int(compounds_per_year)

        if p <= 0 or r < 0 or t <= 0 or n <= 0:
            return "Error: Principal, rate, years, and compounds per year must be positive values."

        future_value = p * math.pow((1 + r / n), (n * t))
        interest_earned = future_value - p

        output = {
            "initial_principal": round(p, 2),
            "annual_rate_pct": f"{annual_rate_pct}%",
            "investment_years": t,
            "total_future_value": round(future_value, 2),
            "total_interest_earned": round(interest_earned, 2),
        }
        return json.dumps(output, indent=2)

    except Exception as e:
        logger.error("Error calculating investment growth: %s", e)
# =============================================================================
# RESOURCES & PROMPTS
# =============================================================================
@mcp.resource("finance://market/watchlist")
def get_market_watchlist() -> str:
    """Read-only market watchlist reference resource."""
    return json.dumps({
        "market": "Global Equities & Crypto",
        "top_stocks": ["AAPL", "NVDA", "TSLA", "MSFT", "GOOGL", "INFY"],
        "top_crypto": ["bitcoin", "ethereum", "solana"],
        "currencies": ["USD", "EUR", "INR", "GBP", "JPY"]
    }, indent=2)


@mcp.prompt()
def market_analysis_prompt(symbol: str = "AAPL") -> str:
    """Generate a structured stock market analysis prompt."""
    return (
        f"Please analyze the financial market performance for stock ticker '{symbol}'. "
        f"1. Check the live stock quote and day range.\n"
        f"2. Summarize recent market news affecting this company.\n"
        f"3. Provide a clear investment outlook summary."
    )


if __name__ == "__main__":
    mcp.run(transport="sse")
