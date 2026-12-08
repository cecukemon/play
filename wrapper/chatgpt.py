from wrapper      import Log, Utils, Headers, Challenges, VM, IP_Info
from .device_ids  import DeviceIDs
from random       import randint, random, choice
from zoneinfo     import ZoneInfo
from curl_cffi    import requests
from datetime     import datetime
from uuid         import uuid4
from json         import loads
from time         import time
from typing       import Any, Optional
from base64       import b64decode
from PIL import Image
from io import BytesIO


class FlaggedError(Exception):
    """Raised when ChatGPT reports unusual activity for this session's IP."""
    pass


class ChatGPT:
    
    REQUEST_TIMEOUT: int = 15
    UPLOAD_TIMEOUT: int = 60
    CONVERSATION_TIMEOUT: int = 300
    
    
    def __init__(self, proxy: str=None, cookies: dict = None, ip_info: list = None) -> Any:
        self.session: requests.session.Session = requests.Session(impersonate="chrome133a")
        self.session.headers = Headers.DEFAULT
        self.data: dict = {}
        self.flagged: bool = False
        self.explicit_device_id: Optional[str] = (cookies or {}).get("oai-did")
        
        if proxy:
            
            self.session.proxies = {
                "all": proxy # format http://user:pass@ip:port
            }
        
        if ip_info is not None:
            self.ip_info: list = ip_info
        else:
            time_start: float = time()
            self.ip_info = IP_Info.fetch_info(self.session)
            Log.Success(f"IP info fetched in {round((time() - time_start) * 1000)}ms")
        
        self.timezone_offset: int = int(datetime.now(ZoneInfo(self.ip_info[5])).utcoffset().total_seconds() / 60)
        self.reacts: list = [
            "location",
            "__reactContainer$" + self._generate_react(),
            "_reactListening" + self._generate_react(),
        ]
        self.window_keys: list = [
            "0",
            "window",
            "self",
            "document",
            "name",
            "location",
            "customElements",
            "history",
            "navigation",
            "locationbar",
            "menubar",
            "personalbar",
            "scrollbars",
            "statusbar",
            "toolbar",
            "status",
            "closed",
            "frames",
            "length",
            "top",
            "opener",
            "parent",
            "frameElement",
            "navigator",
            "origin",
            "external",
            "screen",
            "innerWidth",
            "innerHeight",
            "scrollX",
            "pageXOffset",
            "scrollY",
            "pageYOffset",
            "visualViewport",
            "screenX",
            "screenY",
            "outerWidth",
            "outerHeight",
            "devicePixelRatio",
            "event",
            "clientInformation",
            "screenLeft",
            "screenTop",
            "styleMedia",
            "onsearch",
            "trustedTypes",
            "performance",
            "onappinstalled",
            "onbeforeinstallprompt",
            "crypto",
            "indexedDB",
            "sessionStorage",
            "localStorage",
            "onbeforexrselect",
            "onabort",
            "onbeforeinput",
            "onbeforematch",
            "onbeforetoggle",
            "onblur",
            "oncancel",
            "oncanplay",
            "oncanplaythrough",
            "onchange",
            "onclick",
            "onclose",
            "oncontentvisibilityautostatechange",
            "oncontextlost",
            "oncontextmenu",
            "oncontextrestored",
            "oncuechange",
            "ondblclick",
            "ondrag",
            "ondragend",
            "ondragenter",
            "ondragleave",
            "ondragover",
            "ondragstart",
            "ondrop",
            "ondurationchange",
            "onemptied",
            "onended",
            "onerror",
            "onfocus",
            "onformdata",
            "oninput",
            "oninvalid",
            "onkeydown",
            "onkeypress",
            "onkeyup",
            "onload",
            "onloadeddata",
            "onloadedmetadata",
            "onloadstart",
            "onmousedown",
            "onmouseenter",
            "onmouseleave",
            "onmousemove",
            "onmouseout",
            "onmouseover",
            "onmouseup",
            "onmousewheel",
            "onpause",
            "onplay",
            "onplaying",
            "onprogress",
            "onratechange",
            "onreset",
            "onresize",
            "onscroll",
            "onsecuritypolicyviolation",
            "onseeked",
            "onseeking",
            "onselect",
            "onslotchange",
            "onstalled",
            "onsubmit",
            "onsuspend",
            "ontimeupdate",
            "ontoggle",
            "onvolumechange",
            "onwaiting",
            "onwebkitanimationend",
            "onwebkitanimationiteration",
            "onwebkitanimationstart",
            "onwebkittransitionend",
            "onwheel",
            "onauxclick",
            "ongotpointercapture",
            "onlostpointercapture",
            "onpointerdown",
            "onpointermove",
            "onpointerrawupdate",
            "onpointerup",
            "onpointercancel",
            "onpointerover",
            "onpointerout",
            "onpointerenter",
            "onpointerleave",
            "onselectstart",
            "onselectionchange",
            "onanimationend",
            "onanimationiteration",
            "onanimationstart",
            "ontransitionrun",
            "ontransitionstart",
            "ontransitionend",
            "ontransitioncancel",
            "onafterprint",
            "onbeforeprint",
            "onbeforeunload",
            "onhashchange",
            "onlanguagechange",
            "onmessage",
            "onmessageerror",
            "onoffline",
            "ononline",
            "onpagehide",
            "onpageshow",
            "onpopstate",
            "onrejectionhandled",
            "onstorage",
            "onunhandledrejection",
            "onunload",
            "isSecureContext",
            "crossOriginIsolated",
            "scheduler",
            "alert",
            "atob",
            "blur",
            "btoa",
            "cancelAnimationFrame",
            "cancelIdleCallback",
            "captureEvents",
            "clearInterval",
            "clearTimeout",
            "close",
            "confirm",
            "createImageBitmap",
            "fetch",
            "find",
            "focus",
            "getComputedStyle",
            "getSelection",
            "matchMedia",
            "moveBy",
            "moveTo",
            "open",
            "postMessage",
            "print",
            "prompt",
            "queueMicrotask",
            "releaseEvents",
            "reportError",
            "requestAnimationFrame",
            "requestIdleCallback",
            "resizeBy",
            "resizeTo",
            "scroll",
            "scrollBy",
            "scrollTo",
            "setInterval",
            "setTimeout",
            "stop",
            "structuredClone",
            "webkitCancelAnimationFrame",
            "webkitRequestAnimationFrame",
            "chrome",
            "caches",
            "cookieStore",
            "ondevicemotion",
            "ondeviceorientation",
            "ondeviceorientationabsolute",
            "sharedStorage",
            "documentPictureInPicture",
            "fetchLater",
            "getScreenDetails",
            "queryLocalFonts",
            "showDirectoryPicker",
            "showOpenFilePicker",
            "showSaveFilePicker",
            "originAgentCluster",
            "viewport",
            "onpageswap",
            "onpagereveal",
            "credentialless",
            "fence",
            "launchQueue",
            "speechSynthesis",
            "oncommand",
            "onscrollend",
            "onscrollsnapchange",
            "onscrollsnapchanging",
            "webkitRequestFileSystem",
            "webkitResolveLocalFileSystemURL",
            "define",
            "ethereum",
            "__oai_SSR_HTML",
            "__reactRouterContext",
            "$RC",
            "__oai_SSR_TTI",
            "__reactRouterManifest",
            "__reactRouterVersion",
            "DD_RUM",
            "__REACT_INTL_CONTEXT__",
            "regeneratorRuntime",
            "DD_LOGS",
            "__STATSIG__",
            "__mobxInstanceCount",
            "__mobxGlobals",
            "_g",
            "__reactRouterRouteModules",
            "__SEGMENT_INSPECTOR__",
            "__reactRouterDataRouter",
            "MotionIsMounted",
            "_oaiHandleSessionExpired"
        ]
        
        if cookies:
            self.session.cookies.update(cookies)
        
        time_start: float = time()
        self._seed_device_id()
        self._fetch_cookies()
        self._get_tokens()
        
        self.data["proof_token"] = Challenges.solve_pow(self.data["proofofwork"]["seed"], self.data["proofofwork"]["difficulty"], self.data["config"])
        # Warm the turnstile cache while priming; every request refreshes it again.
        self._refresh_turnstile()
        
        Log.Success(f"Session primed in {round((time() - time_start) * 1000)}ms (cookies, sentinel tokens, proof of work, turnstile)")
    
    def _generate_react(self) -> str:
        n = random() 
        base36 = ''
        chars = '0123456789abcdefghijklmnopqrstuvwxyz'
        x = int(n * 36**10)
        for _ in range(10):
            x, r = divmod(x, 36)
            base36 = chars[r] + base36
        return base36
    
    def _request(self, method: str, url: str, timeout: int, **kwargs: Any) -> requests.models.Response:
        """
        Performs a request with an explicit timeout.
        
        Logs method and URL when the request fails, since curl's timeout
        error itself doesn't say which request timed out.
        
        @param method:  HTTP method.
        @param url:     Request URL.
        @param timeout: Timeout in seconds.
        @return:        The response.
        """
        try:
            return self.session.request(method, url, timeout=timeout, **kwargs)
        except Exception as e:
            Log.Error(f"{method} {url} failed after {timeout}s: {e}")
            raise
    
    def _parse_event_stream(self, stream_data: str) -> str:
        result: list = []
        lines: list = stream_data.strip().split('\n')
        
        for line in lines:
            if line.startswith('data:'):
                
                data_str: str = line[5:].strip()
                
                if data_str == '[DONE]':
                    break
                
                data: dict = loads(data_str)
                
                if isinstance(data, dict):
                    
                    if data.get('o') == 'append' and data.get('p') == '/message/content/parts/0':
                        
                        result.append(data.get('v'))
                        
                    elif data.get('o') == 'patch' and isinstance(data.get('v'), list):
                        
                        for op in data.get('v'):
                            
                            if op.get('o') == 'append' and op.get('p') == '/message/content/parts/0':
                                
                                result.append(op.get('v'))
                                
                    elif 'v' in data and isinstance(data['v'], str):
                        result.append(data['v'])
                        
        return (''.join(result)).replace("\n", "")
    
    def _post_conversation(self, conversation_data: dict) -> str:
        """
        Sends the conversation request, streams the response and logs timings.
        
        @param conversation_data: Payload for the conversation endpoint.
        @return:                  Complete response text.
        """
        
        time_start: float = time()
        
        conversation_url: str = 'https://chatgpt.com/backend-anon/f/conversation'
        
        conversation_request: requests.models.Response = self._request(
            "POST",
            conversation_url,
            timeout=self.CONVERSATION_TIMEOUT,
            json=conversation_data,
            stream=True,
        )
        self.session.cookies.update(conversation_request.cookies)
        
        chunks: list = []
        time_first_byte: float = 0.0
        
        try:
            for chunk in conversation_request.iter_content():
                if not chunk:
                    continue
                
                if time_first_byte == 0.0:
                    time_first_byte = time()
                    Log.Success(f"First response byte received after {round((time_first_byte - time_start) * 1000)}ms (time to first byte)")
                
                chunks.append(chunk)
        except Exception as e:
            Log.Error(f"Streaming from {conversation_url} failed after {round((time() - time_start) * 1000)}ms: {e}")
            raise
        
        encoding: Optional[str] = getattr(conversation_request, "encoding", None) or "utf-8"
        text: str = b"".join(chunks).decode(encoding, errors="replace")
        
        Log.Success(f"Response completed after {round((time() - time_start) * 1000)}ms")
        
        if 'Unusual activity' in text:
            self.flagged = True
            raise FlaggedError(f"IP flagged by chatgpt (status {conversation_request.status_code})")
        
        if '"conversation_id"' not in text:
            Log.Error(f"Conversation response looks invalid (status {conversation_request.status_code}, {len(text)} chars): {text[:500]!r}")
        
        return text
        
    def _seed_device_id(self) -> None:
        """
        Sets the stored oai-did in the cookie jar before the first page load.
        
        Applying it up front means the initial GET / already sends the known
        device id as a cookie, so the session reads as an existing device
        instead of a brand-new one.
        """
        ip: Optional[str] = self.ip_info[0] if self.ip_info else None
        device_id: Optional[str] = self.explicit_device_id or DeviceIDs.get(ip)
        
        if device_id:
            self.session.cookies.delete("oai-did")
            self.session.cookies.set("oai-did", device_id, domain=".chatgpt.com", path="/")
    
    def _fetch_cookies(self) -> None:
        
        time_start: float = time()
        load_site: requests.models.Response = self._request("GET", "https://chatgpt.com", timeout=self.REQUEST_TIMEOUT)
        self.session.cookies.update(load_site.cookies)
        Log.Success(f"ChatGPT cookies fetched in {round((time() - time_start) * 1000)}ms")

        self.data["prod"] = load_site.text.split('data-build="')[1].split('"')[0]
        self._resolve_device_id()
        
        self.start_time: int = int(time() * 1000)
        self.sid: str = str(uuid4())
        
        self.data["config"] = [
            4880,
            datetime.now(ZoneInfo(self.ip_info[5])).strftime(f"%a %b %d %Y %H:%M:%S GMT%z ({datetime.now(ZoneInfo(self.ip_info[5])).tzname()})"),
            4294705152,
            random(),
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36",
            None,
            self.data["prod"],
            "de-DE",
            "de-DE,de,en-US,en",
            random(),
            "webkitGetUserMedia−function webkitGetUserMedia() { [native code] }",
            choice(self.reacts),
            choice(self.window_keys),
            randint(800, 1400) + random(),
            self.sid,
            "",
            20,
            self.start_time
        ]
    
    def _resolve_device_id(self) -> None:
        """
        Finalizes the oai-did used by this session and remembers it per IP.
        
        By now the cookie jar holds either the explicit/stored id (seeded
        before the page load) or the id the server just assigned. That value
        becomes the device id, and it is persisted so a respawned worker on
        the same IP looks like the same device.
        
        The server may set the cookie on a bare domain while the seeded one
        sits on the leading-dot domain, so every oai-did cookie is collapsed
        into a single canonical one to avoid sending duplicates.
        """
        ip: Optional[str] = self.ip_info[0] if self.ip_info else None
        device_id: Optional[str] = self.explicit_device_id or DeviceIDs.get(ip) or self._read_device_cookie()
        
        self.data["device-id"] = device_id
        
        if device_id:
            self.session.cookies.delete("oai-did")
            self.session.cookies.set("oai-did", device_id, domain=".chatgpt.com", path="/")
            DeviceIDs.save(ip, device_id)
    
    def _read_device_cookie(self) -> Optional[str]:
        """
        Returns the assigned oai-did without raising when several domains have it.
        
        @return: The last oai-did value in the jar, or None when absent.
        """
        values: list = [
            cookie.value
            for cookie in self.session.cookies.jar
            if cookie.name == "oai-did" and cookie.value
        ]
        
        return values[-1] if values else None
    
    def _refresh_turnstile(self) -> None:
        """
        Builds a new turnstile token for the next request.
        
        Turnstile tokens are single-use, so a fresh one is generated before
        every conversation request. Only the payload's random values differ
        between calls; the bytecode decompile/key parsing is cached in VM.
        """
        time_start: float = time()
        self.data["turnstile_token"] = VM.get_turnstile(self.data["bytecode"], self.data["vm_token"], str(self.ip_info[:-1]))
        Log.Success(f"Turnstile token refreshed in {round((time() - time_start) * 1000)}ms")
    
    def _get_tokens(self, process_time: int=randint(1400, 2000)) -> None:
        
        self.session.headers = Headers.REQUIREMENTS
        self.session.headers.update({
            'oai-client-version': self.data["prod"],
            'oai-device-id': self.data["device-id"],
        })
        
        p_value: str = Challenges.generate_token(self.data["config"])
        self.data["vm_token"] = p_value
        
        self.data["config"] = [
            4880,
            datetime.now(ZoneInfo(self.ip_info[5])).strftime(f"%a %b %d %Y %H:%M:%S GMT%z ({datetime.now(ZoneInfo(self.ip_info[5])).tzname()})"),
            4294705152,
            random(),
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36",
            None,
            self.data["prod"],
            "de-DE",
            "de-DE,de,en-US,en",
            random(),
            "webkitGetUserMedia−function webkitGetUserMedia() { [native code] }",
            choice(self.reacts),
            choice(self.window_keys),
            process_time + random(),
            self.sid,
            "",
            20,
            self.start_time
        ]
        
        requirements_data: dict = {
            'p': p_value,
        }
        
        time_start: float = time()
        requirements_request: requests.models.Response = self._request("POST", 'https://chatgpt.com/backend-anon/sentinel/chat-requirements', timeout=self.REQUEST_TIMEOUT, json=requirements_data)
        Log.Success(f"Chat requirements (proof of work challenge + turnstile bytecode) received in {round((time() - time_start) * 1000)}ms")

        if requirements_request.status_code == 200:
            self.data["token"] = requirements_request.json().get("token")
            self.data["proofofwork"] = requirements_request.json().get("proofofwork")
            self.data["bytecode"] = requirements_request.json().get("turnstile").get("dx")
        
        else:
            Log.Error("Something went wrong while fetching chat requirements")
    
    def get_conduit(self, next: bool = False) -> str:
        self.session.headers = Headers.CONDUIT
        self.session.headers.update({
            'oai-client-version': self.data["prod"],
            'oai-device-id': self.data["device-id"],
        })
        
        if not next:
            post_data: dict = {
                'action': 'next',
                'fork_from_shared_post': False,
                'parent_message_id': 'client-created-root',
                'model': 'auto',
                'timezone_offset_min': self.timezone_offset,
                'timezone': self.ip_info[5],
                'history_and_training_disabled': True,
                'conversation_mode': {
                    'kind': 'primary_assistant',
                },
                'system_hints': [],
                'supports_buffering': True,
                'supported_encodings': [
                    'v1',
                ],
            }
        
        else:
            post_data: dict = {
                'action': 'next',
                'fork_from_shared_post': False,
                'conversation_id': self.data["conversation_id"],
                'parent_message_id': self.data["parent_message_id"],
                'model': 'auto',
                'timezone_offset_min': self.timezone_offset,
                'timezone': self.ip_info[5],
                'history_and_training_disabled': True,
                'conversation_mode': {
                    'kind': 'primary_assistant',
                },
                'system_hints': [],
                'supports_buffering': True,
                'supported_encodings': [
                    'v1',
                ],
            }
                    
        time_start: float = time()
        conduit_request: requests.models.Response = self._request("POST", 'https://chatgpt.com/backend-anon/f/conversation/prepare', timeout=self.REQUEST_TIMEOUT, json=post_data)
        Log.Success(f"Conduit token fetched in {round((time() - time_start) * 1000)}ms")
        
        if '"status":"ok"' in conduit_request.text:
            return conduit_request.json().get("conduit_token")
        
        else:
            Log.Error("Something went wrong while fetching conduit token: ")
            Log.Error(conduit_request.text)
            return None
    
    def start_conversation(self, message: str) -> None:
        
        conduit_token: str = self.get_conduit()
        self._refresh_turnstile()
        
        time_1: int = randint(6000, 9000)

        self.session.headers = Headers.CONVERSATION
        self.session.headers.update({
            'oai-client-version': self.data["prod"],
            'oai-device-id': self.data["device-id"],
            'oai-echo-logs': f'0,{time_1},1,{time_1 + randint(1000, 1200)}',
            'openai-sentinel-chat-requirements-token': self.data["token"],
            'openai-sentinel-proof-token': self.data["proof_token"],
            'openai-sentinel-turnstile-token': self.data["turnstile_token"],
            'x-conduit-token': conduit_token,
        })

        conversation_data: dict = {
            'action': 'next',
            'messages': [
                {
                    'id': str(uuid4()),
                    'author': {
                        'role': 'user',
                    },
                    'create_time': round(time(), 3),
                    'content': {
                        'content_type': 'text',
                        'parts': [
                            message,
                        ],
                    },
                    'metadata': {
                        'selected_github_repos': [],
                        'selected_all_github_repos': False,
                        'serialization_metadata': {
                            'custom_symbol_offsets': [],
                        },
                    },
                },
            ],
            'parent_message_id': 'client-created-root',
            'model': 'auto',
            'timezone_offset_min': self.timezone_offset,
            'timezone': self.ip_info[5],
            'history_and_training_disabled': True,
            'conversation_mode': {
                'kind': 'primary_assistant',
            },
            'enable_message_followups': True,
            'system_hints': [],
            'supports_buffering': True,
            'supported_encodings': [
                'v1',
            ],
            'client_contextual_info': {
                'is_dark_mode': True,
                'time_since_loaded': randint(3, 6),
                'page_height': 1219,
                'page_width': 3440,
                'pixel_ratio': 1,
                'screen_height': 1440,
                'screen_width': 3440,
            },
            'paragen_cot_summary_display_override': 'allow',
            'force_parallel_switch': 'auto',
        }
        
        conversation_text: str = self._post_conversation(conversation_data)
        
        self.data["conversation_id"] = Utils.between(conversation_text, '"conversation_id":"', '"')
        self.data["parent_message_id"] = Utils.between(conversation_text, '"message_id":"', '"')
        self.response = self._parse_event_stream(conversation_text)

    def upload_image(self, image: str) -> None:
        
        self.session.headers = Headers.REQUIREMENTS
        self.session.headers.update({
            'oai-client-version': self.data["prod"],
            'oai-device-id': self.data["device-id"],
        })
        
        self.file_name: str = str(uuid4())
        
        if image.startswith("data:image"):
            image = image.split(",")[1]
            
        self.file_size: int = len(b64decode(image))
        self.width, self.height = Image.open(BytesIO(b64decode(image))).size
        
        image_data: dict = {
            'file_name': f'{self.file_name}.png',
            'file_size': self.file_size,
            'use_case': 'multimodal',
            'timezone_offset_min': self.timezone_offset,
            'reset_rate_limits': False,
        }
        file_request: requests.models.Response = self._request("POST", 'https://chatgpt.com/backend-anon/files', timeout=self.UPLOAD_TIMEOUT, json=image_data)
        
        self.data["file_id"] = file_request.json().get("file_id")
        upload_url: str = file_request.json().get("upload_url")
        
        self.session.headers = Headers.FILE
        upload_request: requests.models.Response = self._request("PUT", upload_url, timeout=self.UPLOAD_TIMEOUT, data=b64decode(image))

        self.session.headers = Headers.REQUIREMENTS
        self.session.headers.update({
            'oai-client-version': self.data["prod"],
            'oai-device-id': self.data["device-id"],
        })
        
        process_data: dict = {
            'file_id': self.data["file_id"],
            'use_case': 'multimodal',
            'index_for_retrieval': False,
            'file_name': f'{self.file_name}.png',
        }
        
        process_request: requests.models.Response = self._request("POST", 'https://chatgpt.com/backend-anon/files/process_upload_stream', timeout=self.UPLOAD_TIMEOUT, json=process_data)
        
        if "Succeeded processing " in process_request.text:
            return
        else:
            Log.Error("Something went wrong while uploading image")
        
        
        
    def start_with_image(self, message: str, image: str) -> None:
        
        conduit_token: str = self.get_conduit()
        self.upload_image(image)
        self._refresh_turnstile()
        
        time_1: int = randint(6000, 9000)

        self.session.headers = Headers.CONVERSATION
        self.session.headers.update({
            'oai-client-version': self.data["prod"],
            'oai-device-id': self.data["device-id"],
            'oai-echo-logs': f'0,{time_1},1,{time_1 + randint(1000, 1200)}',
            'openai-sentinel-chat-requirements-token': self.data["token"],
            'openai-sentinel-proof-token': self.data["proof_token"],
            'openai-sentinel-turnstile-token': self.data["turnstile_token"],
            'x-conduit-token': conduit_token,
        })

        conversation_data: dict = {
            'action': 'next',
            'messages': [
                {
                    'id': str(uuid4()),
                    'author': {
                        'role': 'user',
                    },
                    'create_time': round(time(), 3),
                    'content': {
                        'content_type': 'multimodal_text',
                        'parts': [
                            {
                                'content_type': 'image_asset_pointer',
                                'asset_pointer': f'file-service://{self.data["file_id"]}',
                                'size_bytes': self.file_size,
                                'width': self.width,
                                'height': self.height,
                            },
                            message,
                        ],
                    },
                    'metadata': {
                        'attachments': [
                            {
                                'id': self.data["file_id"],
                                'size': self.file_size,
                                'name': f'{self.file_name}.png',
                                'mime_type': 'image/png',
                                'width': self.width,
                                'height': self.height,
                                'source': 'local',
                            },
                        ],
                        'selected_github_repos': [],
                        'selected_all_github_repos': False,
                        'serialization_metadata': {
                            'custom_symbol_offsets': [],
                        },
                    },
                },
            ],
            'parent_message_id': 'client-created-root',
            'model': 'auto',
            'timezone_offset_min': self.timezone_offset,
            'timezone': self.ip_info[5],
            'history_and_training_disabled': True,
            'conversation_mode': {
                'kind': 'primary_assistant',
            },
            'enable_message_followups': True,
            'system_hints': [],
            'supports_buffering': True,
            'supported_encodings': [
                'v1',
            ],
            'client_contextual_info': {
                'is_dark_mode': True,
                'time_since_loaded': randint(3, 6),
                'page_height': 1219,
                'page_width': 3440,
                'pixel_ratio': 1,
                'screen_height': 1440,
                'screen_width': 3440,
            },
            'paragen_cot_summary_display_override': 'allow',
            'force_parallel_switch': 'auto',
        }
        
        conversation_text: str = self._post_conversation(conversation_data)
        
        self.data["conversation_id"] = Utils.between(conversation_text, '"conversation_id": "', '"')
        self.data["parent_message_id"] = Utils.between(conversation_text, '"message_id": "', '"')
        self.response = self._parse_event_stream(conversation_text)
    
    def hold_conversation(self, message: str, new: bool = True) -> None:
        self.index = 2000
        
        if new:
            self.start_conversation(message)
        
        conduit_token: str = self.get_conduit(next=True)
        self._refresh_turnstile()
        
        self.index += 3000
        
        time_1: int = randint(self.index, self.index + 3000)

        self.session.headers = Headers.CONVERSATION
        self.session.headers.update({
            'oai-client-version': self.data["prod"],
            'oai-device-id': self.data["device-id"],
            'oai-echo-logs': f'0,{time_1},1,{time_1 + randint(1000, 1200)}',
            'openai-sentinel-chat-requirements-token': self.data["token"],
            'openai-sentinel-proof-token': self.data["proof_token"],
            'openai-sentinel-turnstile-token': self.data["turnstile_token"],
            'x-conduit-token': conduit_token,
        })
        
        if new:
            new_message: str = input("Prompt: ")
        else:
            new_message: str = message
        
        conversation_data: dict = {
            'action': 'next',
            'messages': [
                {
                    'id': str(uuid4()),
                    'author': {
                        'role': 'user',
                    },
                    'create_time': round(time(), 3),
                    'content': {
                        'content_type': 'text',
                        'parts': [
                            new_message,
                        ],
                    },
                    'metadata': {
                        'selected_github_repos': [],
                        'selected_all_github_repos': False,
                        'serialization_metadata': {
                            'custom_symbol_offsets': [],
                        },
                    },
                },
            ],
            'conversation_id': self.data["conversation_id"],
            'parent_message_id': self.data["parent_message_id"],
            'model': 'auto',
            'timezone_offset_min': self.timezone_offset,
            'timezone': self.ip_info[5],
            'history_and_training_disabled': True,
            'conversation_mode': {
                'kind': 'primary_assistant',
            },
            'enable_message_followups': True,
            'system_hints': [],
            'supports_buffering': True,
            'supported_encodings': [
                'v1',
            ],
            'client_contextual_info': {
                'is_dark_mode': True,
                'time_since_loaded': 17,
                'page_height': 1219,
                'page_width': 3440,
                'pixel_ratio': 1,
                'screen_height': 1440,
                'screen_width': 3440,
            },
            'paragen_cot_summary_display_override': 'allow',
            'force_parallel_switch': 'auto',
        }
        
        conversation_text: str = self._post_conversation(conversation_data)
        
        self.data["conversation_id"] = Utils.between(conversation_text, '"conversation_id": "', '"')
        self.data["parent_message_id"] = Utils.between(conversation_text, '"message_id": "', '"')
        
        self.response = self._parse_event_stream(conversation_text)
    
    def ask_question(self, message: str, image: str = None) -> str:
        
        time_start: float = time()
        
        if not image:
            self.start_conversation(message)
        else:
            self.start_with_image(message, image)
        
        Log.Success(f"ask_question finished in {round((time() - time_start) * 1000)}ms total")
        
        return self.response
