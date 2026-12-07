import firebase_admin
import os
import asyncio
import json
from firebase_admin import credentials
import weaviate
import logging

logger = logging.getLogger(__name__)
from dotenv import load_dotenv
from groq import AsyncGroq
from google import genai
from sentence_transformers import SentenceTransformer
from weaviate.classes.init import AdditionalConfig, Timeout


# ============================================================
# ENVIRONMENT VARIABLES
# ============================================================

load_dotenv()

weaviate_url = os.getenv("WEAVIATE_URL")
weaviate_key = os.getenv("WEAVIATE_API_KEY")
#Gemimni models
gemini_api_key = os.getenv("GEMINI_API_KEY")
gemini_model = os.getenv("GEMINI_MODEL")

groq_key = os.getenv("GROQ_API_KEY")
groq_model = os.getenv("GROQ_MODEL")

embedding_model = os.getenv("EMBEDDING_MODEL")

COLLECTION_NAME = os.getenv(
    "WEAVIATE_COLLECTION_NAME",
    "GGI_Knowledge_Base"
)


# ============================================================
# SHARED RESOURCES
# ============================================================

weaviate_client = None
groq_client = None
gemini_client = None
embedding_model_instance = None
firebase_app = None


# ============================================================
# RESOURCE INITIALIZATION
# ============================================================

async def initialize_resources():
    """
    Initialize all shared resources once at application startup.
    """

    global weaviate_client
    global groq_client
    global gemini_client
    global embedding_model_instance
    global firebase_app

    if any(resource is not None for resource in (
        weaviate_client,
        groq_client,
        gemini_client,
        embedding_model_instance,
        firebase_app
    )):
        raise RuntimeError("Resources are already initialized.")

    required_variables = {
        "WEAVIATE_URL": weaviate_url,
        "WEAVIATE_API_KEY": weaviate_key,
        "GROQ_API_KEY": groq_key,
        "GROQ_MODEL": groq_model,
        "GEMINI_API_KEY": gemini_api_key,
        "EMBEDDING_MODEL": embedding_model
    }
    
   

    missing = [
        name for name, value in required_variables.items()
        if not value
    ]

    if missing:
        raise ValueError(
            f"Missing environment variables: {', '.join(missing)}"
        )

    client = None
    groq = None
    gemini = None
    firebase = None

    try:

        
        # 4. Initialize Firebase Admin SDK
        firebase_json = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")

        if firebase_json and firebase_json.strip().startswith("{"):
            firebase_credential = credentials.Certificate(
                json.loads(firebase_json)
            )
        else:
            firebase_credential = credentials.ApplicationDefault()

        project_id = os.getenv("GOOGLE_CLOUD_PROJECT", "")

        logger.info(
                "Firebase project ID configured: %s",
                 repr(project_id)
)
        firebase = firebase_admin.initialize_app(
            firebase_credential,
            {
                "projectId": os.getenv("GOOGLE_CLOUD_PROJECT", "").strip()
            }
        )
        

        # 1. Weaviate asynchronous connection
        client = weaviate.use_async_with_weaviate_cloud(
            cluster_url=weaviate_url,
            auth_credentials=weaviate.auth.AuthApiKey(weaviate_key),
            additional_config=AdditionalConfig(
                timeout=Timeout(
                    init=30,
                    query=60,
                    insert=120
                )
            )
        )

        await client.connect()

        # 2. Groq asynchronous client
        groq = AsyncGroq(
            api_key=groq_key
        )

        # 3. Initialize Google Gemini client
        gemini = genai.Client(
            api_key=gemini_api_key
        )

        # 4. Load embedding model without blocking event loop
        model = await asyncio.to_thread(
            SentenceTransformer,
            embedding_model
        )

        # Assign initialized resources
        weaviate_client = client
        groq_client = groq
        gemini_client = gemini
        embedding_model_instance = model
        firebase_app = firebase

        print("All Wonka resources initialized successfully.")

    except Exception:
        if client is not None:
            await client.close()

        if groq is not None:
            await groq.close()

        if gemini is not None:
            gemini.close()

        
        if firebase is not None:
            firebase_admin.delete_app(firebase)
        raise

# ============================================================
# RESOURCE CLEANUP
# ============================================================

async def close_resources():
    """
    Close network clients and release model reference.
    """

    global weaviate_client
    global groq_client
    global gemini_client
    global embedding_model_instance
    global firebase_app

    if weaviate_client is not None:
        await weaviate_client.close()
        weaviate_client = None

    if groq_client is not None:
        await groq_client.close()
        groq_client = None

    if gemini_client is not None:
        await gemini_client.aio.aclose()
        gemini_client.close()
        gemini_client = None

    embedding_model_instance = None

    if firebase_app is not None:
        firebase_admin.delete_app(firebase_app)
        firebase_app = None

    print("All Wonka resources closed successfully.")
