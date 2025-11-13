# songVocab/agent/models.py
from pydantic import BaseModel, Field
from typing import List, Dict, Optional

# Modèle pour la requête API
class AgentRequest(BaseModel):
    message_request: str = Field(..., description="Description de la chanson et/ou de l'artiste")

# Modèles pour la structure du vocabulaire (basé sur prompt-agents.md)
class VocabPart(BaseModel):
    kanji: str = Field(description="Composant Kanji/Kana de la partie")
    romaji: List[str] = Field(description="Lecture Romaji syllabique pour cette partie")

class VocabularyEntry(BaseModel):
    kanji: str = Field(description="Le mot complet en Kanji/Kana")
    romaji: str = Field(description="Lecture Romaji du mot complet")
    english: str = Field(description="Signification anglaise du mot")
    parts: List[VocabPart] = Field(description="Décomposition du mot")

class VocabularyList(BaseModel):
    vocabulary: List[VocabularyEntry] = Field(description="Liste des mots de vocabulaire extraits")

# Modèle pour la réponse API (retourne le song_id)
class AgentResponse(BaseModel):
    song_id: str = Field(description="ID unique généré pour la chanson, utilisé pour trouver les fichiers")
    message: Optional[str] = Field(None, description="Message de statut ou d'erreur")
