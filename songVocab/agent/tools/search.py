# songVocab/agent/tools/search.py
from duckduckgo_search import DDGS
import logging

logger = logging.getLogger(__name__)

def search_web_serp(query: str, max_results: int = 5) -> str:
    """
    Search for Japanese song lyrics using the SERP API (DuckDuckGo Search).
    Returns a formatted string of search results.
    """
    logger.info(f"Executing search_web_serp with query: {query}")
    results_str = f"Search results for query: '{query}'\n"
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, region='jp-jp', max_results=max_results)) # Search in Japanese region
            if not results:
                results_str += "No results found."
                logger.warning(f"No results found for query: {query}")
            else:
                for i, result in enumerate(results):
                    results_str += f"{i+1}. Title: {result.get('title', 'N/A')}\n"
                    results_str += f"   URL: {result.get('href', 'N/A')}\n"
                    results_str += f"   Snippet: {result.get('body', 'N/A')}\n\n"
        logger.info(f"Search successful for query: {query}")
        return results_str.strip()
    except Exception as e:
        logger.error(f"Error during web search for '{query}': {e}", exc_info=True)
        return f"Error during web search: {e}"
