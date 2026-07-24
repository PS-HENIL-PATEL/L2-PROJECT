"""
Unit tests for Finance & Stock Market Intelligence MCP server tools.
"""

import json
import pytest
from app.mcp_servers.finance_server import (
    get_stock_quote,
    get_crypto_price,
    convert_currency,
    get_financial_news,
    calculate_investment_growth,
)


def test_get_stock_quote_valid():
    result = get_stock_quote("AAPL")
    assert isinstance(result, str)
    data = json.loads(result)
    assert data["symbol"] == "AAPL"
    assert "price" in data
    assert "currency" in data


def test_get_stock_quote_empty():
    result = get_stock_quote("")
    assert "Error: Stock ticker symbol cannot be empty." in result


def test_get_crypto_price_valid():
    result = get_crypto_price("bitcoin", "usd")
    assert isinstance(result, str)
    data = json.loads(result)
    assert data["coin"] == "Bitcoin"
    assert "price" in data


def test_convert_currency_valid():
    result = convert_currency("100", "USD", "INR")
    assert isinstance(result, str)
    data = json.loads(result)
    assert data["amount"] == 100.0
    assert data["from_currency"] == "USD"
    assert data["to_currency"] == "INR"
    assert data["converted_amount"] > 0


def test_convert_currency_invalid_amount():
    result = convert_currency("-10", "USD", "INR")
    assert "Error: Amount must be greater than zero." in result


def test_get_financial_news_valid():
    result = get_financial_news("stock market", "2")
    assert isinstance(result, str)
    data = json.loads(result)
    assert data["topic"] == "stock market"
    assert isinstance(data["news"], list)


def test_calculate_investment_growth_valid():
    result = calculate_investment_growth("10000", "8.5", "10", "12")
    assert isinstance(result, str)
    data = json.loads(result)
    assert data["initial_principal"] == 10000.0
    assert data["investment_years"] == 10.0
    assert data["total_future_value"] > 10000.0
