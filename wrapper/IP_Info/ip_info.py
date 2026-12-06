from typing     import Optional

from curl_cffi  import requests
from zoneinfo   import ZoneInfo

from ..logger   import Log
from ..runtime  import Utils


class IP_Info:
    
    FALLBACK_TIMEZONE: str = "UTC"
    TIMEOUT_SECONDS: int = 5
    
    @staticmethod
    def fetch_info(session: requests.session.Session, fallback: bool = True) -> Optional[list]:
        """
        Collects [ip, city, region, lat, lng, timezone] for the current IP.
        
        Tries a JSON API first and falls back to scraping, since the scraped
        HTML changes regularly and used to crash with an IndexError.
        
        @param session:  Session used for the requests (keeps proxies/headers).
        @param fallback: Use scraping/fallback values when the JSON API fails.
                         When False, returns None instead (useful as a preflight).
        @return:         List with the IP info, timezone always a valid IANA name.
        """
        
        ip_infos: Optional[list] = IP_Info._fetch_from_ipinfo(session)
        
        if ip_infos is None and fallback:
            ip_infos = IP_Info._fetch_from_iplocation(session)
        
        if ip_infos is None:
            if not fallback:
                return None
            
            Log.Error("Could not fetch IP info, using fallback values")
            ip_infos = ["0.0.0.0", "Unknown", "Unknown", "0.0", "0.0", IP_Info.FALLBACK_TIMEZONE]
        
        ip_infos[5] = IP_Info._ensure_timezone(ip_infos[5])
        
        return ip_infos
    
    @staticmethod
    def _ensure_timezone(timezone: Optional[str]) -> str:
        """
        Makes sure the timezone is a valid IANA name, otherwise falls back.
        """
        try:
            ZoneInfo(timezone)
            return timezone
        except Exception:
            return IP_Info.FALLBACK_TIMEZONE
    
    @staticmethod
    def _fetch_from_ipinfo(session: requests.session.Session) -> Optional[list]:
        try:
            info_request: requests.models.Response = session.get('https://ipinfo.io/json', timeout=IP_Info.TIMEOUT_SECONDS)
            
            if info_request.status_code != 200:
                return None
            
            data: dict = info_request.json()
            lat, lng = (data.get('loc') or '0.0,0.0').split(',')
            
            return [
                data.get('ip') or '0.0.0.0',
                data.get('city') or 'Unknown',
                data.get('region') or 'Unknown',
                lat,
                lng,
                data.get('timezone') or IP_Info.FALLBACK_TIMEZONE,
            ]
        
        except Exception as e:
            Log.Error(f"ipinfo.io lookup failed: {e}")
            return None
    
    @staticmethod
    def _fetch_from_iplocation(session: requests.session.Session) -> Optional[list]:
        try:
            info_request: requests.models.Response = session.get('https://iplocation.com/', timeout=IP_Info.TIMEOUT_SECONDS)
            text: str = info_request.text
            
            ip_infos: list = [
                Utils.between(text, '<td><b class="ip">', '<'),
                Utils.between(text, '<td class="city">', '<'),
                Utils.between(text, '<td class="region_name">', '<'),
                Utils.between(text, '<td class="lat">', '<'),
                Utils.between(text, '<td class="lng">', '<'),
            ]
            
            info_request_2: requests.models.Response = session.get('https://ipaddresslocation.net/ip-to-timezone', timeout=IP_Info.TIMEOUT_SECONDS)
            
            ip_infos.append(Utils.between(info_request_2.text, 'Time Zone</dt><dd class="tool-result-row-value"><span class="tool-result-value">', '</span>'))
            
            if any(info is None for info in ip_infos):
                return None
            
            return ip_infos
        
        except Exception as e:
            Log.Error(f"iplocation.com lookup failed: {e}")
            return None
