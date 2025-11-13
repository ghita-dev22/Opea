

import instructor
import ollama
import os
from dotenv import load_dotenv
import logging
from typing import List, Dict
import sys


logger = logging.getLogger(__name__)



logger.debug("VOCAB: Début des importations locales...")
try:

    if not os.path.exists(os.path.join(os.path.dirname(__file__), '..', '__init__.py')):
         logger.warning("VOCAB: Le fichier __init__.py du parent (agent) semble manquant.")

   
    from agent.models import VocabularyList
    logger.debug("VOCAB: Importation de agent.models.VocabularyList réussie.")

except ModuleNotFoundError as e:
     logger.critical(f"ERREUR D'IMPORTATION CRITIQUE dans vocabulary.py: {e}. Impossible d'importer VocabularyList. Vérifiez __init__.py.", exc_info=True)
     sys.exit(f"Arrêt: Échec importation VocabularyList - {e}")
except Exception as e:
     logger.critical(f"ERREUR INATTENDUE lors de l'importation dans vocabulary.py: {e}", exc_info=True)
     sys.exit(f"Arrêt: Échec importation dans vocabulary.py - {e}")


load_dotenv() 


ollama_client_vocab = None
logger.info("VOCAB: Initialisation du client Ollama...")
try:
    ollama_base_url = os.getenv("OLLAMA_BASE_URL")
    if ollama_base_url:
        ollama_client_vocab = ollama.Client(host=ollama_base_url)
        logger.info(f"VOCAB: Utilisation du client Ollama standard avec URL: {ollama_base_url}")
    else:
        ollama_client_vocab = ollama.Client()
        logger.info("VOCAB: Utilisation du client Ollama standard avec URL par défaut.")
    # Test de connexion initial
    ollama_client_vocab.list()
    logger.info("VOCAB: Client Ollama initialisé et connexion testée avec succès.")
except Exception as e:
    logger.error(f"VOCAB: ÉCHEC de l'initialisation du client Ollama: {e}", exc_info=True)

# ---------------------------------------------

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral:7b")
logger.info(f"VOCAB: Modèle Ollama à utiliser: {OLLAMA_MODEL}")

def extract_vocabulary(text: str) -> List[Dict]:
    """
    Extrait le vocabulaire japonais du texte en utilisant Ollama et Instructor.
    Retourne une liste de dictionnaires de vocabulaire ou une liste avec un dict d'erreur.
    """
    logger.info(f"VOCAB: Appel de extract_vocabulary pour texte de longueur {len(text)}")
    if not ollama_client_vocab:
         logger.error("VOCAB: extract_vocabulary appelé mais le client Ollama n'est pas initialisé.")
         return [{"error": "Ollama client for vocabulary extraction is not available"}]
    if not text or text.isspace():
        logger.warning("VOCAB: Texte d'entrée vide pour extract_vocabulary.")
        return [] # Retourne une liste vide pour une entrée vide

   
    prompt = f"""
    Extract ALL Japanese words (nouns, verbs, adjectives, adverbs) from the following text.
    Ignore particles and fixed expressions. Convert words to dictionary form.
    Format EACH word EXACTLY like this JSON example:
    {{
      "kanji": "新しい", "romaji": "atarashii", "english": "new",
      "parts": [ {{ "kanji": "新", "romaji": ["a", "ta", "ra"] }}, {{ "kanji": "し", "romaji": ["shi"] }}, {{ "kanji": "い", "romaji": ["i"] }} ]
    }}
    Ensure romaji is accurate for each part. Do not skip any words. Only output the list of vocabulary entries in valid JSON format wrapped in a 'vocabulary' key, like {{ "vocabulary": [ ...entries... ] }}.

    Text to analyze:
    ---
    {text}
    ---
    """
    logger.debug(f"VOCAB: Prompt envoyé à Ollama:\n{prompt[:500]}...") # Log tronqué

    try:
        logger.info(f"VOCAB: Appel à instructor.ollama.chat.create avec le modèle {OLLAMA_MODEL}...")
        # --- Appel à Ollama via Instructor (méthode fonctionnelle) ---
        response = instructor.ollama.chat.create(
            client=ollama_client_vocab,
            model=OLLAMA_MODEL,
            messages=[{"role": "user", "content": prompt}],
            response_model=VocabularyList, 
            max_retries=1,
        )
        
        logger.info(f"VOCAB: Appel à Ollama réussi. Nombre de mots extraits: {len(response.vocabulary)}")
      
        return [vocab_entry.model_dump() for vocab_entry in response.vocabulary]

    except Exception as e:
       
        logger.error(f"VOCAB: Erreur pendant l'appel à Ollama ou la validation Instructor: {e}", exc_info=True)
        return [{"error": f"Vocabulary extraction failed: {str(e)}"}]

