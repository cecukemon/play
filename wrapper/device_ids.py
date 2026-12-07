from json       import dump, load, JSONDecodeError
from threading  import Lock
from pathlib    import Path
from typing     import Optional

from .logger    import Log


class DeviceIDs:
    """
    Persistent oai-did store keyed by IP.
    
    ChatGPT assigns a new oai-did cookie on every fresh session, which makes
    every worker (and every request) look like a new device. Remembering the
    id per IP lets a worker reuse the same device id for all of its prompts,
    and lets a respawned worker on the same IP continue as the same device.
    """
    
    STORE_FILE: Path = Path(__file__).resolve().parent.parent / "device_ids.json"
    _lock: Lock = Lock()
    _cache: Optional[dict] = None
    
    @classmethod
    def get(cls, ip: Optional[str]) -> Optional[str]:
        """
        Returns the stored device id for an IP, if any.
        
        @param ip: IP address of the proxy.
        @return:   Device id, or None when unknown.
        """
        if not ip:
            return None
        
        with cls._lock:
            return cls._load().get(ip)
    
    @classmethod
    def save(cls, ip: Optional[str], device_id: Optional[str]) -> None:
        """
        Stores the device id for an IP (no-op when already up to date).
        
        Writes atomically so concurrent workers can't corrupt the file.
        
        @param ip:        IP address of the proxy.
        @param device_id: oai-did to remember.
        """
        if not ip or not device_id:
            return
        
        with cls._lock:
            store: dict = cls._load()
            
            if store.get(ip) == device_id:
                return
            
            store[ip] = device_id
            
            try:
                temporary: Path = cls.STORE_FILE.parent / (cls.STORE_FILE.name + ".tmp")
                
                with open(temporary, "w", encoding="utf-8") as file:
                    dump(store, file, indent=2, sort_keys=True)
                
                temporary.replace(cls.STORE_FILE)
            
            except OSError as e:
                Log.Error(f"Could not write {cls.STORE_FILE}: {e}")
    
    @classmethod
    def _load(cls) -> dict:
        """
        Loads and caches the store. Must be called with the lock held.
        """
        if cls._cache is not None:
            return cls._cache
        
        try:
            with open(cls.STORE_FILE, "r", encoding="utf-8") as file:
                cls._cache = load(file)
        
        except FileNotFoundError:
            cls._cache = {}
        
        except (JSONDecodeError, OSError) as e:
            Log.Error(f"Could not read {cls.STORE_FILE}: {e}, starting empty")
            cls._cache = {}
        
        return cls._cache
