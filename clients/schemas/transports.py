from contextlib import AsyncExitStack
from typing import Optional

from schemas.models import Transport
from mcp import StdioServerParameters, stdio_client
from mcp.client.streamable_http import streamablehttp_client


class StdioTransport(Transport):
    """
    Concrete implementation of Transport for stdio connections.
    """

    def __init__(
        self, command: str, args: list[str] = [], env: Optional[dict] = None
    ):
        self.server_params = StdioServerParameters(
            command=command,
            args=args,
            env=env
        )

    async def create_client_context(self, exit_stack: AsyncExitStack):
        """
        Enters the stdio_client into the AsyncExitStack.
        """
        stdio, write = await exit_stack.enter_async_context(stdio_client(self.server_params))
        
        return stdio, write


class HttpTransport(Transport):
    """
    Concrete implementation of Transport for HTTP connections.
    """

    def __init__(self, url: str):
        self.url = url

    async def create_client_context(self, exit_stack: AsyncExitStack):
        """
        Enters the streamablehttp_client into the AsyncExitStack.
        """
        read_stream, write_stream, _ = await exit_stack.enter_async_context(streamablehttp_client(self.url))
        
        return read_stream, write_stream
