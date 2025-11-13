# songVocab/agent/tools/scrape.py
import requests
from bs4 import BeautifulSoup
import logging

logger = logging.getLogger(__name__)

def get_page_content(url: str) -> str:
    """
    Extract text content from a webpage URL.
    Focuses on extracting meaningful text content.
    """
    logger.info(f"Executing get_page_content for URL: {url}")
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    try:
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status() # Raise an exception for bad status codes (4xx or 5xx)

        # Use BeautifulSoup to parse HTML and extract text
        soup = BeautifulSoup(response.content, 'html.parser')

        # Remove script and style elements
        for script_or_style in soup(["script", "style"]):
            script_or_style.decompose()

        # Get text, strip leading/trailing whitespace, and join lines
        text = ' '.join(line.strip() for line in soup.get_text().splitlines() if line.strip())

        # Basic cleaning (optional, might remove useful lyric structure)
        # text = re.sub(r'\s+', ' ', text).strip() # Replace multiple whitespaces with single space

        if not text:
             logger.warning(f"No significant text content found at URL: {url}")
             return "No significant text content found on the page."

        logger.info(f"Successfully extracted content from URL: {url}")
        # Return a limited amount of text to avoid overwhelming the LLM context
        max_chars = 8000 # Adjust as needed based on context window
        return text[:max_chars] + ("..." if len(text) > max_chars else "")

    except requests.exceptions.RequestException as e:
        logger.error(f"Error fetching URL {url}: {e}", exc_info=True)
        return f"Error fetching URL: {e}"
    except Exception as e:
        logger.error(f"Error processing content from URL {url}: {e}", exc_info=True)
        return f"Error processing page content: {e}"
