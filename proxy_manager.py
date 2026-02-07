import random
import threading
from typing import Dict, List, Optional

class ProxyManager:
    """Manages multiple proxies with rotation support."""
    
    def __init__(self):
        self._proxies: List[str] = []
        self._parsed_proxies: List[Dict[str, str]] = []
        self._current_index = 0
        self._lock = threading.Lock()
        self._failed_proxies: set = set()
    
    def set_proxies(self, proxy_text: str):
        """Set proxies from text (one per line in format IP:PORT:USERNAME:PASSWORD)."""
        self._proxies = []
        self._parsed_proxies = []
        self._failed_proxies = set()
        self._current_index = 0
        
        if not proxy_text or not proxy_text.strip():
            return
        
        for line in proxy_text.strip().split('\n'):
            line = line.strip()
            if line and not line.startswith('#'):
                parsed = self._parse_proxy(line)
                if parsed:
                    self._proxies.append(line)
                    self._parsed_proxies.append(parsed)
    
    def _parse_proxy(self, proxy_string: str) -> Optional[Dict[str, str]]:
        """Parse proxy string in format IP:PORT:USERNAME:PASSWORD or IP:PORT."""
        if not proxy_string:
            return None
        
        parts = proxy_string.strip().split(':')
        
        if len(parts) == 4:
            ip, port, username, password = parts
            proxy_url = f"http://{username}:{password}@{ip}:{port}"
            return {'http': proxy_url, 'https': proxy_url}
        elif len(parts) == 2:
            ip, port = parts
            proxy_url = f"http://{ip}:{port}"
            return {'http': proxy_url, 'https': proxy_url}
        else:
            return None
    
    def get_proxy(self) -> Optional[Dict[str, str]]:
        """Get next proxy using round-robin rotation."""
        if not self._parsed_proxies:
            return None
        
        with self._lock:
            available = [p for i, p in enumerate(self._parsed_proxies) 
                        if i not in self._failed_proxies]
            
            if not available:
                self._failed_proxies.clear()
                available = self._parsed_proxies
            
            if not available:
                return None
            
            proxy = self._parsed_proxies[self._current_index % len(self._parsed_proxies)]
            self._current_index = (self._current_index + 1) % len(self._parsed_proxies)
            return proxy
    
    def get_random_proxy(self) -> Optional[Dict[str, str]]:
        """Get a random proxy from the pool."""
        if not self._parsed_proxies:
            return None
        
        available = [p for i, p in enumerate(self._parsed_proxies) 
                    if i not in self._failed_proxies]
        
        if not available:
            self._failed_proxies.clear()
            available = self._parsed_proxies
        
        return random.choice(available) if available else None
    
    def mark_failed(self, proxy: Dict[str, str]):
        """Mark a proxy as failed (temporarily skip it)."""
        try:
            idx = self._parsed_proxies.index(proxy)
            self._failed_proxies.add(idx)
        except ValueError:
            pass
    
    def has_proxies(self) -> bool:
        """Check if any proxies are configured."""
        return len(self._parsed_proxies) > 0
    
    def get_proxy_count(self) -> int:
        """Get number of configured proxies."""
        return len(self._parsed_proxies)
    
    def get_active_count(self) -> int:
        """Get number of active (non-failed) proxies."""
        return len(self._parsed_proxies) - len(self._failed_proxies)
    
    def reset_failures(self):
        """Reset all failed proxy markers."""
        self._failed_proxies.clear()

    def get_proxy_by_index(self, index: int) -> Optional[Dict[str, str]]:
        """Get a specific proxy by index (for dedicated thread assignment)."""
        if not self._parsed_proxies:
            return None
        idx = index % len(self._parsed_proxies)
        return self._parsed_proxies[idx]


proxy_manager = ProxyManager()


def set_proxies(proxy_text: str):
    """Set proxies from text."""
    proxy_manager.set_proxies(proxy_text)


def get_proxy() -> Optional[Dict[str, str]]:
    """Get next proxy using rotation."""
    return proxy_manager.get_proxy()


def get_random_proxy() -> Optional[Dict[str, str]]:
    """Get a random proxy."""
    return proxy_manager.get_random_proxy()


def has_proxies() -> bool:
    """Check if proxies are configured."""
    return proxy_manager.has_proxies()


def get_proxy_count() -> int:
    """Get count of configured proxies."""
    return proxy_manager.get_proxy_count()


def parse_proxy_string(proxy_string: str) -> Optional[Dict[str, str]]:
    """Parse a single proxy string."""
    return proxy_manager._parse_proxy(proxy_string)
