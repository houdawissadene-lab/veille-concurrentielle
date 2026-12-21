import logging
import requests
from bs4 import BeautifulSoup
from src.common.models import RawDocument

logger = logging.getLogger(__name__)

def _published_date(soup: BeautifulSoup) -> str:
    """Date annoncée par la page (balise meta des articles), sinon vide."""
    meta = soup.find('meta', property='article:published_time')
    return (meta.get('content') or '') if meta else ''

def scrape(url: str, source_name: str = "web") -> RawDocument | None:
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (compatible; CI-Bot/1.0)'}
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        title = soup.find('title').get_text(strip=True) if soup.find('title') else ""
        
        published = _published_date(soup)

        for tag in soup(['script', 'style', 'nav', 'footer', 'header']):
            tag.decompose()
        
        content = soup.get_text(separator=' ', strip=True)
        
        if not title and not content:
            logger.warning(f"Page vide ou non extractible : {url}")
            return None
        
        return RawDocument(
            source=source_name,
            url=url,
            title=title,
            content=content[:5000],
            published=published
        )
        
    except Exception as e:
        logger.exception(f"Erreur lors du scraping de {url}")
        return None