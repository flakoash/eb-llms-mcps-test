import os
from typing import Any, Dict, Iterable, List, Optional, Union

from google.genai import Client, types
from google.genai.types import FunctionDeclaration
from mcp import ClientSession
from schemas.models import LLMInterface, LLMResponse, LLMResponsePart, Prompt, Resource, ToolCall


class GeminiInterface(LLMInterface):
    def __init__(self, model_name: str = "gemini-2.0-flash-001") -> None:
        super().__init__(model_name)
        
        self.initialize_client()
        self._context_not_provided = True
        
    def initialize_client(self) -> None:
        gemini_api_key = os.getenv("GEMINI_API_KEY")

        if not gemini_api_key:
            raise ValueError("GEMINI_API_KEY environment variable is not set.")

        self._llm_client = Client(api_key=gemini_api_key)

    def clean_schema(self, schema: Dict[str, Any]) -> Dict:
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
                    schema["properties"][key] = self.clean_schema(
                        schema["properties"][key]
                    )

        return schema

    def convert_mcp_tools_to_gemini(self, mcp_tools: Iterable) -> List:
        """
        Converts MCP tool definitions to the correct format for Gemini API function calling.

        Args:
            mcp_tools (list): List of MCP tool objects with 'name', 'description', and 'inputSchema'.

        Returns:
            list: List of Gemini Tool objects with properly formatted function declarations.
        """
        gemini_tools = []

        for tool in mcp_tools:
            parameters = self.clean_schema(tool.inputSchema)

            function_declaration = FunctionDeclaration(
                name=tool.name, description=tool.description, parameters=parameters
            )

            gemini_tool = types.Tool(function_declarations=[function_declaration])
            gemini_tools.append(gemini_tool)

        return gemini_tools

    def convert_query_to_gemini(self, query: str) -> types.Content:
        """
        Converts a user query into the Gemini API content format.
        Args:
            query (str): The user's input query.
        Returns:
            types.Content: The content object formatted for Gemini API.
        """
        user_prompt_content = types.Content(
            role="user", parts=[types.Part.from_text(text=query)]
        )

        return user_prompt_content
    
    def get_system_context(self, resources: list[Resource], prompts: list[Prompt]) -> list[types.ContentUnionDict]:
        context = []
        
        if prompts:
            prompt_list = [types.Part.from_text(text=f"- {p.name}: {p.prompt}") for p in prompts]
            context.extend(prompt_list)
            
        if resources:
            resource_list = [types.Part.from_text(text=f"- {r.name}: {r.description} \n {r.content}") for r in resources]
            context.extend(resource_list)
            
        context.append(
            types.Content(
                role="model",
                parts=context
            )
        )

        return context

    async def get_model_response(
        self,
        query: str,
        mcp_session: ClientSession,
        tools: Iterable[types.Tool],
        resources: list[Resource] | None,
        prompts: list[Prompt] | None,
        history: list[Any] = []
    ) -> LLMResponse:   

        if resources or prompts and self._context_not_provided:
            safe_resources = resources if resources is not None else []
            safe_prompts = prompts if prompts is not None else []
            resource_context = self.get_system_context(safe_resources, safe_prompts)
            history.extend(resource_context)
            self._context_not_provided = False
            
        gemini_tools = self.convert_mcp_tools_to_gemini(tools)

        user_prompt_content = self.convert_query_to_gemini(query)

        history.extend([user_prompt_content])

        gemini_response = self._llm_client.models.generate_content(
            model=self._model_name,
            contents=history,
            config=types.GenerateContentConfig(
                tools=gemini_tools,
            ),
        )

        parsed_parts = []

        for candidate in gemini_response.candidates:
            if candidate.content.parts:
                for part in candidate.content.parts:
                    if isinstance(part, types.Part):
                        if part.function_call:
                            function_call = part.function_call
                            tool_call = ToolCall(
                                name=part.function_call.name,
                                args=part.function_call.args,
                            )
                            parsed_parts.append(LLMResponsePart(tool_call=tool_call))
                        elif part.text:
                            parsed_parts.append(LLMResponsePart(text=part.text))
    
        return LLMResponse(parts=parsed_parts)

    async def process_llm_response_content(
        self,
        llm_response: LLMResponse,
        query: str,
        mcp_session: ClientSession,
        available_tools: List[Any],
        history: List[Any],
    ) -> str:
        final_text = []

        user_prompt_content = self.convert_query_to_gemini(query)

        for part in llm_response.parts:
            if part.tool_call:
                tool_name = part.tool_call.name
                tool_args = part.tool_call.args

                print(
                    f"\n[Gemini requested tool call: {tool_name} with args {tool_args}]"
                )

                try:
                    result = await mcp_session.call_tool(tool_name, tool_args)
                    function_response = {"result": result.content}
                except Exception as e:
                    function_response = {"error": str(e)}

                function_response_part = types.Part.from_function_response(
                    name=tool_name, response=function_response
                )

                function_response_content = types.Content(
                    role="tool", parts=[function_response_part]
                )

                history.append(types.Part.from_function_call(
                    **part.tool_call.__dict__
                ))
                
                history.append(function_response_content)
                
                gemini_response = self._llm_client.models.generate_content(
                    model=self._model_name,
                    contents=history,
                    config=types.GenerateContentConfig(
                        tools=self.convert_mcp_tools_to_gemini(available_tools),
                    ),
                )

                parts = gemini_response.candidates[0].content.parts
                
                if parts and parts[0].text is not None:
                    final_text.append(parts[0].text)
                else:
                    final_text.append("")
            else:
                final_text.append(part.text or "")

        return "\n".join(final_text)
    
    def record_resource(self, query_date, response, history):
        pass
