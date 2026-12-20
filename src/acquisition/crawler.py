import logging
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse

logger = logging.getLogger(__name__)

def extract_urls(start_url: str, max_urls: int = 20) -> list[str]:
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (compatible; CI-Bot/1.0)'}
        response = requests.get(start_url, headers=headers, timeout=10)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        domain = urlparse(start_url).netloc
        
        urls = set()
        for link in soup.find_all('a', href=True):
            full_url = urljoin(start_url, link['href'])
            parsed = urlparse(full_url)
            
            if parsed.netloc == domain and parsed.scheme in ['http', 'https']:
                clean_url = parsed._replace(fragment='').geturl()
                urls.add(clean_url)
                
            if len(urls) >= max_urls:
                break
                
        logger.info(f"Crawling: {len(urls)} URLs trouvées depuis {start_url}")
        return list(urls)
        
    except Exception as e:
        logger.exception(f"Erreur lors du crawling de {start_url}")
        return []