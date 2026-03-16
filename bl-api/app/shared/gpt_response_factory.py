import logging
import json
from typing import List, Dict, Any
from app.services.auth_service.models import AuthorizedUser
from app.services.llama_service.models import Message, LLama_Payload, Tool
from app.services.llama_service.llama_service import LLamaService
from app.services.claude_service.models import ClaudeMessage, ClaudeTool, ClaudePayload
from app.services.claude_service.claude_service import ClaudeService
from app.services.openai_services.models import OpenAIMessage, OpenAITool, OpenAIPayload
from app.services.openai_services.openai_service import OpenAIService
from app.utils.config import settings

logger = logging.getLogger(__name__)


async def generate_gpt_response(
    authorized_user: AuthorizedUser,
    ai_id: str,
    prompt_setting: Dict[str, Any],
    prompts: List[Dict[str, Any]],
    tools: List[Dict[str, Any]],
    values: Dict[str, Any],
    invoice_required: bool = False,
    custom_model: str = "llama-3-7b"
) -> Dict[str, Any]:
    gpt_response = {
        "payload": None,
        "response": None,
        "response_data": None
    }

    if ai_id.upper() == "CLAUDE":
        gpt_tools: List[ClaudeTool] = None
        if tools:
            gpt_tools = []
            for current_tool in tools:
                tool_vars = current_tool.get("tool", {}).get("var", [])
                tool_data = current_tool.get("tool", {}).get("content", None)
                if tool_data:
                    tool_data["function"]["description"] = replace_values_intp_text(
                        tool_data["function"]["description"], values, tool_vars
                    )
                    tool_fields = tool_data["function"]["parameters"]["properties"].keys()
                    for current_field in tool_fields:
                        tool_data["function"]["parameters"]["properties"][current_field]["description"] = replace_values_intp_text(
                            tool_data["function"]["parameters"]["properties"][current_field]["description"],
                            values,
                            tool_vars
                        )
                    gpt_tools.append(Tool(**tool_data))

        prompt_list = generate_promp(ai_id, prompts, values)
        claude_payload = ClaudePayload(
            messages=prompt_list,
            temperature=prompt_setting.get("temperature", 0.0),
            max_tokens=prompt_setting.get("max_tokens", 2000),
            top_p=prompt_setting.get("top_p", 0.5),
            stream=prompt_setting.get("stream", False),
            tools=gpt_tools
        )

        claude_service = ClaudeService(authorized_client=authorized_user)
        claude_response = claude_service.claude_completion_with_client_service(claude_payload, False)
        logger.info(f"Response from Claude: {claude_response}")
        gpt_response["payload"] = claude_payload.dict()

        if not tools:
            gpt_response["response_data"] = claude_response
            gpt_response["response"] = claude_response.content[0].text.strip()
        else:
            tool_response = claude_response.content[0].text.strip()
            gpt_response["response_data"] = tool_response
            gpt_response["response"] = tool_response["name"].strip()

    elif ai_id.upper() == "OPENAI":
        # Rama para realizar la llamada a OpenAI usando los modelos y servicio de OpenAI
        gpt_tools: List[OpenAITool] = None
        if tools:
            gpt_tools = []
            for current_tool in tools:
                tool_vars = current_tool.get("tool", {}).get("var", [])
                tool_data = current_tool.get("tool", {}).get("content", None)
                if tool_data:
                    tool_data["function"]["description"] = replace_values_intp_text(
                        tool_data["function"]["description"], values, tool_vars
                    )
                    tool_fields = tool_data["function"]["parameters"]["properties"].keys()
                    for current_field in tool_fields:
                        tool_data["function"]["parameters"]["properties"][current_field]["description"] = replace_values_intp_text(
                            tool_data["function"]["parameters"]["properties"][current_field]["description"],
                            values,
                            tool_vars
                        )
                    gpt_tools.append(OpenAITool(**tool_data))

        prompt_list = generate_promp(ai_id, prompts, values)

        openai_payload = OpenAIPayload(
            messages=prompt_list,
            temperature=prompt_setting.get("temperature", 0.0),
            max_tokens=prompt_setting.get("max_tokens", 2000),
            top_p=prompt_setting.get("top_p", 0.5),
            stream=prompt_setting.get("stream", False),
            tools=gpt_tools
        )

        openai_service = OpenAIService(authorized_client=authorized_user)
        openai_response = openai_service.openai_completion_with_client_service(openai_payload, False)
        gpt_response["payload"] = openai_payload.dict()

        # Si no se incluyen herramientas, se procesa la respuesta como string
        if not tools:
            gpt_response["response_data"] = openai_response.to_dict()
            # Se asume que openai_response["response"] es un string
            gpt_response["response"] = openai_response.choices[0].message.content.strip()
        else:
            tool_response = openai_response.choices[0].message.tool_calls[0].function
            tool_response = tool_response.dict()
            #tool_response["arguments"]=json.loads(tool_response["arguments"])
            logger.info(f"tool_response: {tool_response}")
            gpt_response["response_data"] = tool_response
            gpt_response["response"] = tool_response["name"].strip()

    else:
        gpt_tools: List[Tool] = None
        if tools:
            gpt_tools = []
            for current_tool in tools:
                tool_vars = current_tool.get("tool", {}).get("var", [])
                tool_data = current_tool.get("tool", {}).get("content", None)
                if tool_data:
                    tool_data["function"]["description"] = replace_values_intp_text(
                        tool_data["function"]["description"], values, tool_vars
                    )
                    tool_fields = tool_data["function"]["parameters"]["properties"].keys()
                    for current_field in tool_fields:
                        tool_data["function"]["parameters"]["properties"][current_field]["description"] = replace_values_intp_text(
                            tool_data["function"]["parameters"]["properties"][current_field]["description"],
                            values,
                            tool_vars
                        )
                    gpt_tools.append(Tool(**tool_data))

        prompt_list = generate_promp(ai_id, prompts, values)
        #json_mensajes = json.dumps([msg.dict() for msg in prompt_list_v2], indent=2)
        # print(f"prompt_list_v2: {json_mensajes}")
        # prompt_list = [
        #     {
        #         "role": "user",
        #         "content": "Capital de Ecuador"
		# 	}
		# ]
        llama_payload = LLama_Payload(
            messages=prompt_list,
            tools=gpt_tools,
            temperature=prompt_setting.get("temperature", 0.0),
            max_tokens=prompt_setting.get("max_tokens", 2000),
            top_p=prompt_setting.get("top_p", 0.5),
            stream=prompt_setting.get("stream", False)
        )

        llama_service = LLamaService(authorized_client=authorized_user, llama_id=ai_id, custom_model=custom_model)
        llama_response = await llama_service.llama_completion_with_client_service(llama_payload, invoice_required)
        gpt_response["payload"] = llama_payload.dict()
        
        if not tools:
            gpt_response["response_data"] = llama_response
            logger.info(f"Response from Llama: {llama_response}")
            #gpt_response["response"] = llama_response["choices"][0]["message"]["content"].strip()
            gpt_response["response"] = llama_response.get("choices", [{}])[0].get("message", {}).get("content", "Se produjo un error al generar la respuesta. Intenta nuevamente.").strip()
        else:
            tool_response = llama_response["choices"][0]["message"]["tool_calls"][0]["function"]
            gpt_response["response_data"] = tool_response
            gpt_response["response"] = tool_response["name"].strip()

    return gpt_response


def replace_values_intp_text(prompt_text: str, values: Dict[str, Any], prompt_vars: List[str]) -> str:
    for current_var in prompt_vars:
        placeholder = f"{{{current_var}}}"
        prompt_text = prompt_text.replace(placeholder, str(values.get(current_var, "")))
    return prompt_text


def generate_promp(ai_id: str, prompts: List[Dict[str, Any]], values: Dict[str, Any]):
    llama_prompt_list: List[Message] = []
    claude_prompt_list: List[ClaudeMessage] = []
    openai_prompt_list: List[OpenAIMessage] = []  # Se utiliza OpenAIMessage para la rama OPENAI

    for current_prompt in prompts:
        prompt_vars = current_prompt.get("var", [])
        prompt_role = current_prompt.get("role", "user")
        prompt_text = current_prompt.get("content", "")
        prompt_text = replace_values_intp_text(prompt_text, values, prompt_vars)

        if ai_id.upper() == "CLAUDE":
            claude_prompt_list.append(ClaudeMessage(role=prompt_role, content=prompt_text))
        elif ai_id.upper() == "OPENAI":
            openai_prompt_list.append(OpenAIMessage(role=prompt_role, content=prompt_text))
        else:
            llama_prompt_list.append(Message(role=prompt_role, content=prompt_text))

    if ai_id.upper() == "CLAUDE":
        return claude_prompt_list
    elif ai_id.upper() == "OPENAI":
        return openai_prompt_list
    else:
        return llama_prompt_list
