import json
from typing import Any, List, Iterable
from mcp import ClientSession
from mcp import types
import openai
from openai.types.chat import ChatCompletionMessageParam
from schemas.models import LLMInterface, LLMResponse, LLMResponsePart, OpenAIToolCall, Resource, Prompt


def clean_schema(schema: dict[str, Any]) -> dict:
    """
    Recursively removes 'title' fields from the JSON schema.

    Args:
        schema (dict): The schema dictionary.

    Returns:
        dict: Cleaned schema without 'title' fields.
    """
    if isinstance(schema, dict):
        schema.pop("title", None) 
        
        if "properties" in schema and isinstance(schema["properties"], dict):
            for key in schema["properties"]:
                schema["properties"][key] = clean_schema(schema["properties"][key])

    return schema


class OpenAIInterface(LLMInterface):
    def __init__(self, model_name: str = 'gpt-4o', api_key: str = None):
        super().__init__(model_name, api_key)
        self._llm_client = openai.AsyncOpenAI()

    async def initialize_client(self) -> None:
        """
        Initializes the OpenAI client.
        """
        self._llm_client = openai.AsyncOpenAI(api_key=self._api_key)

    def convert_mcp_tools_to_openai(self, mcp_tools: list[types.Tool]) -> list[dict]:
        """
        Get available tools from the MCP server in OpenAI format.

        Returns:
            A list of tools in OpenAI format.
        """
        openai_tools = []
        
        for tool in mcp_tools:
            openai_tools.append({
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": clean_schema(tool.inputSchema)
                }
            })
            
        return openai_tools

    def get_system_context(self, resources: list[Resource], prompts: list[Prompt]) -> dict[str, str] | list[dict[str, str]]:
        """
        Get the system context for the LLM based on available resources.

        Args:
            resources (list[Resource]): The list of available resources.

        Returns:
            dict[str, str]: The system context for the LLM.
        """
        context = []
        
        if prompts:
            prompt_list = "\n".join([f"- {p.name}: {p.prompt}" for p in prompts])
            context.append({
                "role": "system",
                "content": prompt_list
            })

        if resources:
            resource_list = "\n".join([f"- {r.name}: {r.description} \n {r.content}" for r in resources])
            context.append({
                "role": "system",
                "content": resource_list
            })
        
        return context

    async def get_model_response(
        self,
        query: str,
        mcp_session: ClientSession,
        tools: list[types.Tool],
        resources: list[Resource] | None,
        prompts: list[Prompt] | None,
        history: list[ChatCompletionMessageParam] = []
    ) -> LLMResponse:
        """
        Sends a query to the LLM and gets its raw response.

        Args:
            query (str): The user's input query.
            tools (Iterable[Any]): A list of tools available to the LLM,
                                   converted to the LLM-specific format.
            resources (Optional[List[types.Resource]]): The resources available for the LLM.
            history (Optional[List[Any]]): Conversation history, if applicable.

        Returns:
            LLMResponse: The raw response object from the LLM provider.
                         This should be a standardized representation across providers
                         for easier processing.
        """
        openai_tools = self.convert_mcp_tools_to_openai(tools)
        
        history.append({"role": "user", "content": query})
        
        if resources or prompts:  
            resource_context = self.get_system_context(resources, prompts)
            history.extend(resource_context)

        response = await self._llm_client.chat.completions.create(
            model=self._model_name,
            messages=history,
            tools=openai_tools,
            tool_choice="auto",
        )

        parsed_parts = []
        if response.choices and response.choices[0].message:
            assistant_message = response.choices[0].message
            if assistant_message.tool_calls:
                for tool_call_openai in assistant_message.tool_calls:
                    tool_name = tool_call_openai.function.name
                    tool_arguments = json.loads(tool_call_openai.function.arguments)
                    tool_call = OpenAIToolCall(
                        name=tool_name,
                        args=tool_arguments,
                        id=tool_call_openai.id if hasattr(tool_call_openai, 'id') else None
                    )
                    parsed_parts.append(LLMResponsePart(tool_call=tool_call))
            elif assistant_message.content:
                parsed_parts.append(LLMResponsePart(text=assistant_message.content))
                
        return LLMResponse(parts=parsed_parts)

    async def process_llm_response_content(
        self,
        llm_response: LLMResponse,
        query: str,
        history: List[Any],
        mcp_session: ClientSession,
        available_tools: List[Any],
    ) -> str:
        """
        Processes the LLM's response content, handling tool calls and appending text.

        Args:
            llm_response: The response object from the LLM provider.
            user_prompt_content: The original user prompt in the LLM's content format.
            history: The conversation history, including previous prompts and responses.
            mcp_session: The MCP ClientSession for calling tools.
            function_declarations: The LLM-specific tool declarations used for the generation.

        Returns:
            str: The final text generated by the LLM after processing.
        """
        last_message = []
        
        available_tools = self.convert_mcp_tools_to_openai(available_tools)

        for part in llm_response.parts:
            if part.tool_call:
                tool_name = part.tool_call.name
                tool_args = part.tool_call.args
                tool_call_id = part.tool_call.id

                print(f"\n[OpenAI requested tool call: {tool_name} with args {tool_args}]")
                
                history.append(
                    {"role": "assistant", "tool_calls": [
                        {"id": tool_call_id,
                         "type": "function",
                         "function": {"name": tool_name, "arguments":  json.dumps(tool_args)}
                         }
                    ]}
                )

                try:
                    result = await mcp_session.call_tool(tool_name, tool_args)
                    tool_output_content = result.content
                except Exception as e:
                    raise RuntimeError(
                        f"Error calling tool {tool_name}: {str(e)}"
                    )
                
                tool_output_content_texts = [c.text for c in tool_output_content]
                joined_content = "\n".join(tool_output_content_texts)
                
                history.append({
                    "role": "tool",
                    "tool_call_id": tool_call_id,
                    "content": joined_content
                })
                
                response_after_tool = await self._llm_client.chat.completions.create(
                    model=self._model_name,
                    messages=history,
                    tools=available_tools,
                    tool_choice="auto",
                )

                if response_after_tool.choices and response_after_tool.choices[0].message:
                    message_after_tool = response_after_tool.choices[0].message
                    if message_after_tool.content:
                        last_message.append(message_after_tool.content)
                        
                        history.append({"role": "assistant", "content": message_after_tool.content})
                        
            elif part.text:
                last_message.append(part.text)
                
                history.append({"role": "assistant", "content": part.text})

        return "\n".join(last_message)