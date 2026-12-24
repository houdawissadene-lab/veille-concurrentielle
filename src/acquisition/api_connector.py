import logging
import requests
from src.common.models import RawDocument

logger = logging.getLogger(__name__)

def fetch_from_api(api_url: str, api_key: str = None, source_name: str = "api") -> list[RawDocument]:
    try:
        headers = {}
        if api_key:
            headers['Authorization'] = f'Bearer {api_key}'

        response = requests.get(api_url, headers=headers, timeout=10)
        response.raise_for_status()

        data = response.json()
        articles = data.get('articles', []) if isinstance(data, dict) else data

        documents = []
        for item in articles:
            doc = RawDocument(
                source=source_name,
                url=item.get('url', ''),
                title=item.get('title', ''),
                content=item.get('description', '') or item.get('content', ''),
                published=item.get('publishedAt', '')
            )
            documents.append(doc)

        logger.info(f"API Connector: {len(documents)} documents récupérés depuis {api_url}")
        return documents

    except Exception as e:
        logger.exception(f"Erreur lors de l'appel API : {api_url}")
        return []