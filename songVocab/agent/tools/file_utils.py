# songVocab/agent/tools/file_utils.py
import os
import re
import json
import logging
from typing import List, Dict

logger = logging.getLogger(__name__)

OUTPUTS_DIR = "outputs"
LYRICS_DIR = os.path.join(OUTPUTS_DIR, "lyrics")
VOCAB_DIR = os.path.join(OUTPUTS_DIR, "vocabulary")

def generate_song_id(artist: str, title: str) -> str:
    """
    Create a URL-safe song ID from the artist and title.
    """
    logger.info(f"Generating song ID for Artist: '{artist}', Title: '{title}'")
    # Combine, lower, replace space with underscore
    text = f"{artist}_{title}".lower()
    # Remove invalid characters (allow letters, numbers, underscore, hyphen)
    text = re.sub(r'[^\w\-]+', '', text)
    # Ensure it's not empty
    if not text:
        text = "unknown_song"
    logger.info(f"Generated song ID: {text}")
    return text

def save_results(song_id: str, lyrics: str, vocabulary: List[Dict]) -> str:
    """
    Save lyrics and vocabulary to files in the outputs directory.
    """
    logger.info(f"Executing save_results for song_id: {song_id}")
    try:
        # Create directories if they don't exist
        os.makedirs(LYRICS_DIR, exist_ok=True)
        os.makedirs(VOCAB_DIR, exist_ok=True)

        # Define file paths
        lyrics_path = os.path.join(LYRICS_DIR, f"{song_id}.txt")
        vocab_path = os.path.join(VOCAB_DIR, f"{song_id}.json")

        # Save lyrics
        with open(lyrics_path, 'w', encoding='utf-8') as f:
            f.write(lyrics)
        logger.info(f"Lyrics saved to: {lyrics_path}")

        # Save vocabulary
        with open(vocab_path, 'w', encoding='utf-8') as f:
            json.dump(vocabulary, f, ensure_ascii=False, indent=2)
        logger.info(f"Vocabulary saved to: {vocab_path}")

        return f"Successfully saved lyrics and vocabulary for song_id: {song_id}"

    except Exception as e:
        logger.error(f"Error saving results for song_id {song_id}: {e}", exc_info=True)
        return f"Error saving results: {e}"
