from comps import MicroService, ServiceOrchestrator
import os
from comps.cores.mega.constants import ServiceType
from fastapi import HTTPException, Body, FastAPI
from pydantic import BaseModel
import logging
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
import requests


# Configuration du logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

# Environment variables - use service names from docker-compose
EMBEDDING_SERVICE_HOST_IP = os.getenv("EMBEDDING_SERVICE_HOST_IP", "embedding-server")
EMBEDDING_SERVICE_PORT = os.getenv("EMBEDDING_SERVICE_PORT", "6000")
LLM_SERVICE_HOST_IP = os.getenv("LLM_SERVICE_HOST_IP", "ollama-server")
LLM_SERVICE_PORT = os.getenv("LLM_SERVICE_PORT", "11434")  # Ollama uses 11434
TTS_HOST_IP = os.getenv("TTS_SERVICE_HOST_IP", "tts-server")
TTS_PORT = os.getenv("TTS_SERVICE_PORT", "5500")
JAEGER_HOST = os.getenv("JAEGER_HOST", "jaeger")
JAEGER_PORT = os.getenv("JAEGER_PORT", "14268")

# Définir le modèle de données pour les requêtes
class RequestData(BaseModel):
    messages: list = []
    model: str = "llama2"
    stream: bool = False
    tts_enabled: bool = False
    voice: str = "default"
    language: str = "fr"
    tts_service: str = "tts-server"  # Default to our Docker TTS service

# Configuration Jaeger pour utiliser OTLP
def setup_jaeger():
    try:
        # Configure the tracer to export to Jaeger
        provider = TracerProvider()
        # Use the Docker service name for Jaeger
        otlp_exporter = OTLPSpanExporter(
            endpoint=f"http://{JAEGER_HOST}:{JAEGER_PORT}/api/traces"
        )
        provider.add_span_processor(BatchSpanProcessor(otlp_exporter))
        trace.set_tracer_provider(provider)
        return trace.get_tracer(__name__)
    except Exception as e:
        logger.warning(f"Erreur lors de la configuration de Jaeger: {str(e)}")
        return trace.get_tracer(__name__)

class ExampleService:
    def __init__(self, host="0.0.0.0", port=8001):
        self.tracer = setup_jaeger()
        logger.info("Initializing ExampleService")
        self.host = host
        self.port = port
        self.endpoint = "/v1/example-service"
        self.megaservice = ServiceOrchestrator()

    def add_remote_service(self):
        try:
            logger.debug("=== Configuration des services ===")
            
            # Configure services using Docker service names
            services_config = [
                {
                    "name": "embedding",
                    "host": EMBEDDING_SERVICE_HOST_IP,
                    "port": EMBEDDING_SERVICE_PORT,
                    "endpoint": "/v1/embeddings",
                    "type": ServiceType.EMBEDDING,
                    "enabled": True
                },
                {
                    "name": "llm",
                    "host": LLM_SERVICE_HOST_IP,
                    "port": LLM_SERVICE_PORT,
                    "endpoint": "/v1/chat/completions",
                    "type": ServiceType.LLM,
                    "enabled": True
                },
                {
                    "name": "tts",
                    "host": TTS_HOST_IP,
                    "port": TTS_PORT,
                    "endpoint": "/v1/tts",  # Adjust according to your TTS service API
                    "type": ServiceType.TTS,
                    "enabled": True
                }
            ]

            # Configuration et ajout des services
            for config in services_config:
                if not config.get("enabled", True):
                    continue
                
                logger.debug(f"Adding service {config['name']} at {config['host']}:{config['port']}")
                service = MicroService(
                    name=config["name"],
                    host=config["host"],
                    port=config["port"],
                    endpoint=config["endpoint"],
                    use_remote_service=True,
                    service_type=config["type"]
                )
                self.megaservice.add(service)
                logger.debug(f"Service {config['name']} ajouté avec succès")

            # Configuration du flux
            logger.debug("Configuring service flow")
            self.megaservice.flow_to(
                self.megaservice.services["embedding/MicroService"],
                self.megaservice.services["llm/MicroService"]
            )
            self.megaservice.flow_to(
                self.megaservice.services["llm/MicroService"],
                self.megaservice.services["tts/MicroService"]
            )

            logger.debug("=== Configuration des services terminée ===")
            return self.start()
            
        except Exception as e:
            logger.error(f"Erreur lors de la configuration des services: {str(e)}", exc_info=True)
            raise

    async def handle_request(self, request_data: RequestData):
        with self.tracer.start_as_current_span("handle_request") as span:
            try:
                # Convertir Pydantic en dict
                request = request_data.dict() if hasattr(request_data, 'dict') else request_data.model_dump()
                logger.debug("=== Début du traitement de la requête ===")
                logger.debug(f"Requête reçue: {request}")

                messages = request.get("messages", [])
                if messages:
                    prompt = messages[0].get("content", "")
                    logger.debug(f"Prompt extrait: {prompt}")
                else:
                    prompt = ""
                    logger.warning("Aucun message trouvé dans la requête")

                # Préparation des requêtes
                embedding_request = {
                    "input": prompt,
                    "model": "all-MiniLM-L6-v2"
                }

                llm_request = {
                    "model": request.get("model", "llama2"),
                    "messages": messages,
                    "stream": request.get("stream", False)
                }

                # Ajout de la requête TTS si nécessaire
                tts_request = None
                if request.get("tts_enabled", False):
                    tts_request = {
                        "text": "",  # Sera rempli avec la réponse du LLM
                        "voice": request.get("voice", "default"),
                        "language": request.get("language", "fr"),
                        "service": request.get("tts_service", "tts-server")
                    }

                # Exécution du flux
                logger.debug("Démarrage de l'exécution du flux...")
                try:
                    request_payload = {
                        "embedding": embedding_request,
                        "llm": llm_request
                    }
                    if tts_request:
                        request_payload["tts"] = tts_request

                    response = await self.megaservice.schedule(request_payload)
                    logger.debug(f"Réponse reçue du flux: {response}")
                    
                    # Fallback en cas d'échec du flux
                    if not response or isinstance(response, str) and "error" in response.lower():
                        logger.warning("Flux a échoué, utilisation du fallback direct au service TTS")
                        
                        # Obtenir le texte de réponse du LLM (si disponible), sinon utiliser une réponse par défaut
                        if isinstance(response, dict) and "text" in response:
                            response_text = response["text"]
                        else:
                            response_text = f"Le flux a échoué, mais voici une réponse de secours à votre message: {prompt}"
                        
                        # Appel direct au service TTS
                        try:
                            tts_url = f"http://{TTS_HOST_IP}:{TTS_PORT}/v1/tts"
                            tts_payload = {
                                "text": response_text,
                                "language": request.get("language", "fr"),
                                "voice": request.get("voice", "default")
                            }
                            
                            tts_response = requests.post(tts_url, json=tts_payload, timeout=30)
                            if tts_response.status_code == 200:
                                tts_data = tts_response.json()
                                response = {
                                    "text": response_text,
                                    "audio": tts_data.get("audio", ""),
                                    "format": tts_data.get("format", "mp3"),
                                    "encoding": tts_data.get("encoding", "base64")
                                }
                            else:
                                logger.error(f"Erreur avec le service TTS: {tts_response.status_code}")
                                response = {"text": response_text, "error": "TTS service unavailable"}
                        except Exception as tts_error:
                            logger.error(f"Erreur lors de l'appel au service TTS: {str(tts_error)}")
                            response = {"text": response_text, "error": f"TTS service error: {str(tts_error)}"}
                    
                except Exception as flow_error:
                    logger.error(f"Erreur dans l'exécution du flux: {str(flow_error)}")
                    raise

                logger.debug("=== Fin du traitement de la requête ===")
                span.set_attribute("request.type", "api_call")
                span.set_attribute("tts_enabled", request.get("tts_enabled", False))
                return response

            except Exception as e:
                logger.error(f"Erreur générale: {str(e)}", exc_info=True)
                raise HTTPException(status_code=500, detail=str(e))

    async def _test_service(self, service_name):
        try:
            full_service_name = f"{service_name}/MicroService"
            logger.debug(f"Services disponibles: {self.megaservice.services}")
            logger.debug(f"Recherche du service: {full_service_name}")
            
            if full_service_name in self.megaservice.services:
                service = self.megaservice.services[full_service_name]
                # Vérification basique du service
                return {
                    "status": "ok", 
                    "service_info": {
                        "name": service.name,
                        "host": service.host,
                        "port": service.port,
                        "endpoint": service.endpoint,
                        "type": str(service.service_type)
                    }
                }
                
            return {
                "status": "not_found",
                "available_services": list(self.megaservice.services.keys()),
                "searched_service": full_service_name
            }
        except Exception as e:
            logger.error(f"Erreur lors du test du service {service_name}: {str(e)}")
            return {"status": "error", "message": str(e), "service": service_name}

    def start(self):
        logger.info("Démarrage de l'orchestrateur...")
        
        self.service = MicroService(
            name=self.__class__.__name__,
            service_role="MEGASERVICE",
            host=self.host,
            port=self.port,
            endpoint=self.endpoint,
            input_datatype=None,
            output_datatype=None,
        )

        # Créer une référence à self pour l'utiliser dans les routes
        service_instance = self

        @self.service.app.get("/")
        async def root():
            return {"message": "Service is running. Use /v1/example-service for API calls."}

        @self.service.app.get("/test-services")
        async def test_services():
            services_status = {}
            try:
                services_status["embedding"] = await service_instance._test_service("embedding")
                services_status["llm"] = await service_instance._test_service("llm")
                services_status["tts"] = await service_instance._test_service("tts")
                
                logger.debug(f"Services disponibles: {service_instance.megaservice.services.keys()}")
                logger.debug(f"Statut des services: {services_status}")
                
                return services_status
            except Exception as e:
                logger.error(f"Erreur lors du test des services: {str(e)}")
                return {"status": "error", "message": str(e)}

        @self.service.app.get("/test-tts")
        async def test_tts():
            logger.debug("Test du service TTS...")
            try:
                text = "Ceci est un test de synthèse vocale"
                
                # Essayer d'utiliser le service TTS Docker
                try:
                    tts_url = f"http://{TTS_HOST_IP}:{TTS_PORT}/v1/tts"
                    tts_payload = {
                        "text": text,
                        "language": "fr",
                        "voice": "default"
                    }
                    
                    logger.debug(f"Calling TTS service at {tts_url}")
                    tts_response = requests.post(tts_url, json=tts_payload, timeout=15)
                    
                    if tts_response.status_code == 200:
                        tts_data = tts_response.json()
                        return {
                            "status": "success", 
                            "response": {
                                "text": text,
                                "audio": tts_data.get("audio", ""),
                                "format": tts_data.get("format", "mp3"),
                                "encoding": tts_data.get("encoding", "base64")
                            }
                        }
                    else:
                        logger.warning(f"TTS service returned status {tts_response.status_code}")
                        return {
                            "status": "error",
                            "message": f"TTS service returned status {tts_response.status_code}"
                        }
                        
                except Exception as tts_error:
                    logger.error(f"Erreur lors de l'appel au service TTS: {str(tts_error)}")
                    return {"status": "error", "message": str(tts_error)}
                    
            except Exception as e:
                logger.error(f"Erreur lors du test TTS: {str(e)}")
                return {"status": "error", "message": str(e)}

        @self.service.app.post(self.endpoint)
        async def handle_endpoint(request_data: RequestData):
            return await self.handle_request(request_data)

        # Démarrer le service
        self.service.start()
        return self.service

# Point d'entrée principal
if __name__ == "__main__":
    example = ExampleService()
    example.add_remote_service()