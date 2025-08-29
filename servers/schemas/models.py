from pathlib import Path

import yaml
from pydantic import BaseModel, Field, ValidationError


class ServerConfig(BaseModel):
    name: str = Field(
        ...,
        description="The name of the MCP server."
    )
    host: str = Field(
        default="0.0.0.0",
        description="The host address to bind to."
    )
    port: int = Field(
        default=8050,
        description="The port to listen on."
    )


class PathsConfig(BaseModel):
    sales_prompts_path: Path = Field(
        ...,
        description="Path to the sales analyst prompt file."
    )
    python_prompts_path: Path | None = Field(
        ...,
        description="Path to the Python prompt file."
    )
    sales_data: Path = Field(
        ...,
        description="Path to the sales data JSON file."
    )
    db_schema: Path = Field(
        ...,
        description="Path to the database schema JSON file."
    )
    output_dir: Path = Field(
        Path("output"),
        description="Directory for all output files."
    )
    query_result: Path = Field(
        Path("output/query_result.json"),
        description="Path for the query results JSON."
    )
    plot_dir: Path = Field(
        Path("output/plots"),
        description="Directory for plot images."
    )
    plot_file: Path = Field(
        Path("output/plots/sales.png"),
        description="Path for the saved revenue plot."
    )


class FinanceAPIConfig(BaseModel):
    url: str = Field(
        ...,
        description="Base URL for the finance API."
    )
    period: str = Field(
        default="annual",
        description="The period for which to fetch financial data (e.g., 'annual', 'quarterly')."
    )
    
    
class ServerAppConfig(BaseModel):
    server: ServerConfig
    paths: PathsConfig
    finance_api: FinanceAPIConfig

    @classmethod
    def load_from_yaml(cls, path: str):
        try:
            with open(path, "r") as f:
                data = yaml.safe_load(f)
            return cls(**data)
        except (IOError, yaml.YAMLError, ValidationError) as e:
            print(f"Error loading or validating config file: {e}")
            raise
print("hello world")  # This line is just a placeholder for the context provided.