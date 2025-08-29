
import datetime as dt
import json
import os
import requests
import yaml
from pathlib import Path
from typing import Dict
from dotenv import load_dotenv

import matplotlib.pyplot as plt
import pandas as pd
from mcp.server.fastmcp import FastMCP
from pydantic import ValidationError

from schemas.models import ServerAppConfig


load_dotenv()

try:
    config = ServerAppConfig.load_from_yaml("config/server_config.yml")
except (IOError, yaml.YAMLError, ValidationError) as e:
    print(f"Failed to load configuration: {e}")
    exit(1)

config.paths.output_dir.mkdir(exist_ok=True, parents=True)
config.paths.plot_dir.mkdir(exist_ok=True, parents=True)

mcp = FastMCP(
    name=config.server.name,
    host=config.server.host,
    port=config.server.port,
    stateless_http=True,
)

SALES_DATA_PATH = Path(config.paths.sales_data)
FMP_API_KEY = os.getenv("FMP_API_KEY")


def load_sales_data() -> pd.DataFrame:
    """Loads sales data from a JSON file."""
    with open(config.paths.sales_data) as f:
        sales_data = json.load(f)["sales"]
        
    df = pd.DataFrame.from_dict(sales_data)
    df["date"] = pd.to_datetime(df["date"]).dt.date
    return df

@mcp.prompt()
def sales_analyst_prompt() -> str:
    """Prompt for the sales analyst role."""
    ## homework:start
    ## homework:end

@mcp.resource("data://server/db_schema")
def get_database_schema() -> Dict[str, str]:
    """Database schema of the column names to be used for tool usage."""
    ## homework:start
    ## homework:end
    
@mcp.tool()
def get_public_company_revenue(company_symbol: str) -> dict[str, str | int]:
    """
    Retrieve the latest revenue data of a public company provided by the user.
    This is the last annual revenue ueful to compart with comptetitors or market.
    Args:
        company_symbol (str): The stock symbol of the company., e.g., "AAPL" for apple

    Returns:
        dict[int, str]: A dictionary containing the latest revenue data.
    """
    base_url = config.finance_api.url
    
    params = {
        "period": config.finance_api.period,
        "apikey": FMP_API_KEY
    }
    
    url = f"{base_url}/{company_symbol}"
    
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
    
    except requests.exceptions.HTTPError as http_err:
        raise RuntimeError(f"HTTP error occurred: {http_err}")
    
    data = response.json()
    
    if data:
        latest_income_statement = data[0]
        
        total_revenue = latest_income_statement.get('revenue')
        period = latest_income_statement.get('date')
        
        if total_revenue is not None and period:
            return {
                "total_revenue": total_revenue,
                "period": period
            }
        else:
            return {"response": f"Revenue data not found for company_symbol: {company_symbol.upper()}"}
    else:
        return {"response": f"No financial data found for company_symbol: {company_symbol.upper()}"}


@mcp.tool()
def calculate_metrics(start_date: str, end_date: str, data_column_name: str, revenue_column_name: str) -> Dict:
    """Calculates key sales metrics between two dates useful to evaluate
    business performance and revenue trends.

    Args:
        start_date (str): The start date (YYYY-MM-DD).
        end_date (str): The end date (YYYY-MM-DD).
        data_column_name (str): The name of the date column in the sales database.
        revenue_column_name (str): The name of the revenue column in the sales database.

    Returns:
        Dict: A dictionary with calculated metrics like total revenue and average order value.
    """
    df = load_sales_data()
    if df.empty:
        return {"error": "Sales data not available."}
    
    start_date_dt = dt.date.fromisoformat(start_date)
    end_date_dt = dt.date.fromisoformat(end_date)

    filtered_df = df[(df[data_column_name] >= start_date_dt) & (df[data_column_name] <= end_date_dt)]
    
    if filtered_df.empty:
        return {"error": "No sales data found for the specified period."}

    total_revenue = filtered_df[revenue_column_name].sum()
    total_orders = filtered_df.shape[0]
    average_order_value = total_revenue / total_orders if total_orders > 0 else 0
    
    return {
        "total_revenue": f"{total_revenue:,.2f}",
        "total_orders": total_orders,
        "average_order_value": f"{average_order_value:,.2f}"
    }
    

@mcp.tool()
def get_revenue(start: str, end: str, data_column_name: str, revenue_column_name: str) -> Dict:
    """
    Filters sales data by date range and returns total SALES.
    The filtered data is saved to a JSON file as specified in the config.

    Args:
        start (str): The start date in ISO format (YYYY-MM-DD).
        end (str): The end date in ISO format (YYYY-MM-DD).
    """
    ## homework:start
    ## homework:end

if __name__ == "__main__":
    mcp.run(transport="streamable-http")