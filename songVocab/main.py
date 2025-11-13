

from fastapi import FastAPI, HTTPException, status
import logging
import uvicorn
import sys
import os


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stdout
)
logger = logging.getLogger(__name__)
# ------------------------------

# --- Importations de l'agent (après config logging) ---
logger.info("MAIN: Début des importations...")
try:
    # Vérification de la structure des packages
    if not os.path.exists('agent/__init__.py'):
        logger.critical("ERREUR CRITIQUE: Le fichier agent/__init__.py est MANQUANT !")
        sys.exit("Arrêt: Fichier package manquant agent/__init__.py")
    if not os.path.exists('agent/tools/__init__.py'):
        logger.critical("ERREUR CRITIQUE: Le fichier agent/tools/__init__.py est MANQUANT !")
        sys.exit("Arrêt: Fichier package manquant agent/tools/__init__.py")

    logger.info("MAIN: Importation de agent.models...")
    from agent.models import AgentRequest, AgentResponse
    logger.info("MAIN: Importation de agent.agent...")
    from agent.agent import run_agent
    logger.info("MAIN: Importations réussies.")

except ModuleNotFoundError as e:
    logger.critical(f"ERREUR D'IMPORTATION CRITIQUE dans main.py: {e}. Impossible de démarrer. Vérifiez les __init__.py et les noms de fichiers.", exc_info=True)
    sys.exit(f"Arrêt: Échec importation critique - {e}")
except Exception as e:
     logger.critical(f"ERREUR INATTENDUE lors des importations dans main.py: {e}", exc_info=True)
     sys.exit(f"Arrêt: Erreur importation inattendue - {e}")


logger.info("MAIN: Création de l'instance FastAPI...")
app = FastAPI(
    title="SongVocab Agent API",
    description="API to find song lyrics and extract vocabulary.",
    version="0.1.0"
)
logger.info("MAIN: Instance FastAPI créée.")

@app.on_event("startup")
async def startup_event():
    logger.info("MAIN: Événement Startup API...")


@app.post("/api/agent",
            response_model=AgentResponse,
            summary="Process song request to find lyrics and vocabulary",
            status_code=status.HTTP_200_OK
            )
async def process_song_request(request: AgentRequest):
    """
    Endpoint principal pour traiter les requêtes de chansons via l'agent.
    """
    logger.info(f"MAIN: Requête reçue sur /api/agent pour: {request.message_request}")
    try:
    
        song_id, error_message = run_agent(request.message_request)

      
        if error_message:
            logger.error(f"MAIN: L'agent a retourné une erreur: {error_message}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Agent processing failed: {error_message}"
            )

        if not song_id:
             logger.error("MAIN: L'agent a terminé mais n'a pas retourné de song_id.")
             raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Agent finished processing, but failed to produce a final song ID."
            )

     
        logger.info(f"MAIN: Traitement réussi par l'agent. Song ID: {song_id}")
        return AgentResponse(song_id=song_id, message="Processing successful.")

    except HTTPException:
        # Permet aux erreurs HTTP levées par l'agent ou ici d'être gérées par FastAPI
        raise
    except Exception as e:
        # Capture les erreurs inattendues non gérées
        logger.exception(f"MAIN: Exception non gérée dans l'endpoint /api/agent: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An unexpected server error occurred: {str(e)}"
        )

@app.get("/", summary="Health check endpoint")
async def root():
    logger.debug("MAIN: Requête reçue sur / (health check)")
    return {"message": "SongVocab API is running."}

# --- Point d'entrée pour Uvicorn ---
if __name__ == "__main__":
    logger.info("MAIN: Le script est exécuté directement. Lancement d'Uvicorn...")
  
    uvicorn.run(app, host="0.0.0.0", port=8000)
    logger.info("MAIN: Uvicorn terminé.")

