from json        import dumps, loads
from base64      import b64decode, b64encode
from random      import randint, random
from threading   import Lock
from time        import time
from .decompiler import Decompiler
from .parse      import Parser
from ..logger    import Log


class VM:
    
    html_object: str = dumps({"x":0,"y":1219,"width":37.8125,"height":30,"top":1219,"right":37.8125,"bottom":1249,"left":0}, separators=(',', ':'))
    
    # Decompiling the bytecode and parsing its keys only depends on the
    # (turnstile bytecode, p token) pair, so the result is cached and reused
    # for every turnstile token built from the same challenge.
    _prepared_cache: dict = {}
    _prepared_lock: Lock = Lock()
    PREPARED_CACHE_MAX: int = 16

    @staticmethod
    def xor(e, t):
        t = str(t)
        e = str(e)
        n = ""

        for r in range(len(e)):
            n += chr(ord(e[r]) ^ ord(t[r % len(t)]))

        return n
    
    @staticmethod
    def get_turnstile(turnstile: str, token: str, ip_info: str) -> str:
        """
        Builds a fresh turnstile token.
        
        The token is single-use, so this must be called before every request
        that sends it. The costly work (decompiling the bytecode and parsing
        its keys) is cached per (turnstile, token) pair; only the payload with
        its per-call random values is rebuilt each time.
        
        @param turnstile: Turnstile bytecode (turnstile.dx from chat-requirements).
        @param token:     The p token that produced that bytecode.
        @param ip_info:   IP fingerprint (ip, city, region, lat, lng).
        @return:          A fresh turnstile token.
        """
        
        time_start: float = time()
        
        xor_key, keys = VM._prepare(turnstile, token)
        payload: dict = VM._build_payload(keys, xor_key, ip_info)
        
        turnstile_token: str = b64encode(VM.xor(dumps(payload, separators=(',', ':')), xor_key).encode("utf-8")).decode("utf-8")
        
        Log.Success(f"Turnstile token generated in {round((time() - time_start) * 1000)}ms total")
        
        return turnstile_token
    
    @staticmethod
    def _prepare(turnstile: str, token: str) -> tuple[str, dict]:
        """
        Returns (xor_key, keys) for the given challenge, cached when possible.
        
        The lock makes the decompiler (which keeps its state on the class)
        safe to use from multiple worker threads sharing the cache.
        
        @param turnstile: Turnstile bytecode.
        @param token:     The p token that produced that bytecode.
        @return:          (xor_key, parsed keys).
        """
        cache_key: tuple = (turnstile, token)
        
        with VM._prepared_lock:
            cached = VM._prepared_cache.get(cache_key)
            
            if cached is not None:
                Log.Success("Turnstile bytecode reused from cache (decompile and key parsing skipped)")
                return cached
            
            time_start: float = time()
            
            decompiled: str = Decompiler.decompile_vm(turnstile, token)
            time_decompiled: float = time()
            Log.Success(f"Turnstile bytecode decompiled in {round((time_decompiled - time_start) * 1000)}ms")
            
            xor_key, keys = Parser.parse_keys(decompiled)
            Log.Success(f"Turnstile VM bytecode executed (keys parsed) in {round((time() - time_decompiled) * 1000)}ms")
            
            if len(VM._prepared_cache) >= VM.PREPARED_CACHE_MAX:
                VM._prepared_cache.pop(next(iter(VM._prepared_cache)))
            
            VM._prepared_cache[cache_key] = (xor_key, keys)
            
            return xor_key, keys
    
    @staticmethod
    def _build_payload(keys: dict, xor_key: str, ip_info: str) -> dict:
        """
        Builds the turnstile payload, filling in the per-call random values.
        
        @param keys:     Parsed keys from the bytecode.
        @param xor_key:  XOR key parsed from the bytecode.
        @param ip_info:  IP fingerprint.
        @return:         Payload to be XORed and base64-encoded.
        """
        payload: dict = {}
    
        for key, value in keys.items():
            try:
                value = float(value)
            except:
                ...
            
            if isinstance(value, float):
                payload[key] = b64encode(VM.xor(str(value), xor_key).encode("utf-8")).decode("utf-8")
                
            elif "singlebtoa" in value:
                payload[key] = b64encode(value.split("singlebtoa(")[1].split(")")[0].encode("utf-8")).decode("utf-8")
            
            elif "doublexor" in value:
                number: str = value.split("doublexor(")[1].split(")")[0]
                value_1: str = b64encode(VM.xor(number, number).encode("utf-8")).decode("utf-8")
                value_2: str = b64encode(VM.xor(value_1, value_1).encode("utf-8")).decode("utf-8")
                payload[key] = b64encode(value_2.encode("utf-8")).decode("utf-8")
            
            elif "ipinfo" in value:
                payload[key] = b64encode(VM.xor(ip_info, xor_key).encode("utf-8")).decode("utf-8")
            
            elif "element" in value:
                payload[key] = b64encode(VM.xor(VM.html_object, xor_key).encode()).decode()

            elif "location" in value:
                location: str = 'https://chatgpt.com/'
                payload[key] = b64encode(VM.xor(location, xor_key).encode("utf-8")).decode("utf-8")
            
            elif "random_1" in value:
                random_value: float = random()
                payload[key] = b64encode(VM.xor(str(random_value), str(random_value)).encode("utf-8")).decode("utf-8")
            
            elif "random_2" in value:
                payload[key] = random()
            
            elif "vendor" in value:
                vendor_info: str = '["Google Inc.","Win32",8,0]'
                payload[key] = b64encode(VM.xor(vendor_info, xor_key).encode("utf-8")).decode("utf-8")
            
            elif "localstorage" in value:
                payload[key] = b64encode(VM.xor('oai/apps/hasDismissedTeamsNoAuthUpsell,oai/apps/lastSeenNoAuthTrialsBannerAt,oai-did,oai/apps/noAuthGoUpsellModalDismissed,oai/apps/hasDismissedBusinessFreeTrialUpsellModal,oai/apps/capExpiresAt,statsig.session_id.1792610830,oai/apps/hasSeenNoAuthImagegenNux,oai/apps/lastPageLoadDate,client-correlated-secret,statsig.stable_id.1792610830,oai/apps/debugSettings,oai/apps/hasDismissedPlusFreeTrialUpsellModal,oai/apps/tatertotInContextUpsellBannerV2,search.attributions-settings', xor_key).encode("utf-8")).decode("utf-8")
            
            elif "history" in value:
                payload[key] = b64encode(VM.xor(str(randint(1, 5)), xor_key).encode()).decode()
            
            else:
                print(f"UNKNOWN ITEM WTFFFF {key},{value}")
        
        return payload
