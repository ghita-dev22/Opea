# songVocab/agent/agent.py
import ollama
import instructor
import os
import re
import logging
from dotenv import load_dotenv
from typing import List, Dict, Optional, Tuple

from agent.prompts import AGENT_PROMPT
from agent.tools.search import search_web_serp
from agent.tools.scrape import get_page_content
from agent.tools.vocabulary import extract_vocabulary
from agent.tools.file_utils import generate_song_id, save_results

logger = logging.getLogger(__name__)
load_dotenv()

# Configure the Ollama client (can be shared with vocabulary tool if structured well)
try:
    ollama_base_url = os.getenv("OLLAMA_BASE_URL")
    if ollama_base_url:
        client = ollama.Client(host=ollama_base_url)
    else:
        client = ollama.Client()
    # Test connection
    client.list() # Throws exception if cannot connect
    logger.info("Ollama client initialized successfully for agent.")
except Exception as e:
    logger.error(f"Failed to initialize Ollama client for agent: {e}", exc_info=True)
    client = None

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral:7b")

# Dictionary mapping tool names to functions
AVAILABLE_TOOLS = {
    "search_web_serp": search_web_serp,
    "get_page_content": get_page_content,
    "extract_vocabulary": extract_vocabulary,
    "generate_song_id": generate_song_id,
    "save_results": save_results,
}

def parse_tool_call(text: str) -> Optional[Tuple[str, Dict]]:
    """Parses the 'Tool: tool_name(arg1="value1", ...)' format."""
    match = re.search(r"Tool:\s*(\w+)\((.*)\)", text)
    if not match:
        return None

    tool_name = match.group(1).strip()
    args_str = match.group(2).strip()

    args = {}
    # Simple parsing, might need to be more robust for complex args
    try:
        # Find all key="value" pairs
        arg_matches = re.findall(r'(\w+)\s*=\s*"(.*?)"', args_str)
        for key, value in arg_matches:
            args[key] = value # Store as string, tool function should handle type
    except Exception as e:
        logger.error(f"Failed to parse arguments '{args_str}' for tool '{tool_name}': {e}")
        return None # Indicate parsing failure

    if tool_name not in AVAILABLE_TOOLS:
        logger.warning(f"LLM tried to call unknown tool: {tool_name}")
        return None

    return tool_name, args


def run_agent(user_request: str, max_steps: int = 10) -> Tuple[Optional[str], Optional[str]]:
    """
    Runs the ReAct agent loop.
    Returns (song_id, error_message)
    """
    if not client:
        return None, "Ollama client is not available."

    history = [
        {"role": "system", "content": AGENT_PROMPT},
        {"role": "user", "content": f"Please process the following request: {user_request}"}
    ]
    final_song_id = None

    for step in range(max_steps):
        logger.debug(f"\n--- Agent Step {step + 1} ---")
        logger.debug(f"History: {history}")

        try:
            response = client.chat(
                model=OLLAMA_MODEL,
                messages=history
            )
            assistant_message = response['message']['content']
            logger.debug(f"LLM Response: {assistant_message}")
            history.append({"role": "assistant", "content": assistant_message})

            if "FINISHED" in assistant_message:
                logger.info("Agent indicates task is finished.")
                # Try to extract the song_id from the final message or history if needed
                # For now, assume save_results returns the song_id properly via tool result
                break

            tool_call = parse_tool_call(assistant_message)

            if tool_call:
                tool_name, tool_args = tool_call
                logger.info(f"Executing Tool: {tool_name} with args: {tool_args}")

                tool_function = AVAILABLE_TOOLS.get(tool_name)
                if tool_function:
                    try:
                        # Execute the tool function with keyword arguments
                        tool_result = tool_function(**tool_args)

                        # Special handling for save_results to capture song_id
                        if tool_name == "save_results":
                             # Assuming save_results returns a success message containing the ID
                             # Or potentially the tool itself could store the last used song_id
                             match = re.search(r"song_id:\s*(\S+)", str(tool_result))
                             if match:
                                 final_song_id = match.group(1)
                                 logger.info(f"Captured song_id: {final_song_id}")


                        logger.debug(f"Tool Result: {tool_result}")
                        # Add tool result back into history for the next LLM turn
                        history.append({"role": "tool", "content": str(tool_result)}) # Ollama API might expect 'tool' role or similar

                    except TypeError as te:
                         logger.error(f"Argument mismatch calling tool '{tool_name}' with args {tool_args}: {te}")
                         history.append({"role": "tool", "content": f"Error: Argument mismatch for tool {tool_name}. Details: {te}"})
                    except Exception as e:
                        logger.error(f"Error executing tool {tool_name}: {e}", exc_info=True)
                        history.append({"role": "tool", "content": f"Error executing tool {tool_name}: {e}"})
                else:
                    logger.warning(f"Parsed tool '{tool_name}' not found in AVAILABLE_TOOLS.")
                    history.append({"role": "tool", "content": f"Error: Tool '{tool_name}' is not available."})
            else:
                logger.debug("No tool call found in LLM response.")
                # Decide if we should continue or stop if no tool is called and not FINISHED

        except Exception as e:
            logger.error(f"Error during agent loop step {step + 1}: {e}", exc_info=True)
            return final_song_id, f"Agent loop failed: {e}"

    if step == max_steps - 1:
        logger.warning("Agent reached maximum steps without finishing.")
        return final_song_id, "Agent reached maximum steps."

    if not final_song_id:
         # Attempt to find song_id in the last assistant message if save_results wasn't called/successful
         if history and history[-1]['role'] == 'assistant':
             last_msg = history[-1]['content']
             # A bit fragile, depends on LLM's final output format
             match = re.search(r'song_id:\s*(\S+)', last_msg)
             if match:
                 final_song_id = match.group(1)
                 logger.info(f"Recovered song_id from final message: {final_song_id}")

    if not final_song_id:
        return None, "Agent finished but failed to determine the final song ID."

    return final_song_id, None # Success
