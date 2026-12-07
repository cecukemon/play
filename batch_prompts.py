import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from random import uniform
from time import sleep
from typing import Optional
from threading import current_thread

from curl_cffi import requests

from wrapper import ChatGPT, FlaggedError, Headers, IP_Info, Log


JSONL_FILE: str = "restaurant_prompts.jsonl"
OUTPUT_FILE: str = "restaurant_answers.jsonl"
PARALLEL_CALLS: int = 4
JITTER_SECONDS: float = 5.0  # max random delay before a worker starts
PER_PROMPT_DELAY_SECONDS: tuple = (1.0, 3.0)  # random pause between prompts (min, max)
WEBSHARE_API_KEY: Optional[str] = os.getenv("WEBSHARE_API_KEY")
WEBSHARE_PROXY_LIST_URL: str = "https://proxy.webshare.io/api/v2/proxy/list/?mode=backbone&page_size=100"
WEBSHARE_COUNTRY_CODE: Optional[str] = None  # e.g. "us", "de" (residential geo targeting)
WEBSHARE_SESSION_ID: Optional[str] = None  # extra session id; API usernames are already sticky
MAX_PROXY_ATTEMPTS: int = 30  # how many proxies to try before giving up


def load_prompts(filename: str) -> list:
    """
    Reads prompts from a jsonl file where each line looks like {"prompt": "..."}.
    
    @param filename: Path of the jsonl file.
    @return:         List of prompt strings.
    """
    prompts: list = []
    
    with open(filename, "r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            line = line.strip()
            
            if not line:
                continue
            
            try:
                prompts.append(json.loads(line)["prompt"])
            except (KeyError, json.JSONDecodeError) as e:
                Log.Error(f"Skipping {filename}:{line_number}: {e}")
    
    return prompts


def build_username(username: str) -> str:
    """
    Returns the residential backbone username.
    
    Webshare already returns usernames that encode country and a sticky
    session (e.g. "bveimwqv-GB-1" is base "bveimwqv", country GB, session 1),
    so the username is used as-is. Appending another session id would make it
    invalid. If WEBSHARE_SESSION_ID is set explicitly, it is appended.
    
    @param username: Username from the Webshare API.
    @return:         Username to authenticate with.
    """
    if WEBSHARE_SESSION_ID:
        return f"{username}-{WEBSHARE_SESSION_ID}"
    
    return username


def load_proxies() -> list:
    """
    Fetches the residential proxy list from the Webshare API.
    
    Uses the WEBSHARE_API_KEY environment variable for authentication.
    Residential plans use backbone mode (p.webshare.io + username/password),
    so every proxy becomes http://{user-with-params}:{pass}@p.webshare.io:{port}.
    
    @return: List of http proxy URLs.
    """
    if not WEBSHARE_API_KEY:
        Log.Error("WEBSHARE_API_KEY environment variable is not set")
        return []
    
    try:
        response = requests.get(
            WEBSHARE_PROXY_LIST_URL,
            headers={"Authorization": f"Token {WEBSHARE_API_KEY}"},
            timeout=15,
        )
        response.raise_for_status()
        data: dict = response.json()
    except Exception as e:
        Log.Error(f"Could not fetch the Webshare proxy list: {e}")
        return []
    
    results: list = data.get("results", [])
    Log.Info(f"Webshare API returned count={data.get('count')}, results={len(results)}")
    
    if not results:
        Log.Error(f"No proxies in response: {str(data)[:500]}")
        return []
    
    if WEBSHARE_COUNTRY_CODE:
        country: str = WEBSHARE_COUNTRY_CODE.upper()
        results = [item for item in results if item.get("country_code") == country]
        Log.Info(f"Filtered to country {country}: {len(results)} proxies")
    
    proxies: list = []
    
    for item in results:
        if not item.get("valid", True):
            continue
        
        proxy_address: str = item.get("proxy_address") or "p.webshare.io"
        port: int = item.get("port")
        username: str = item.get("username")
        password: str = item.get("password")
        
        if not port:
            continue
        
        if username and password:
            username = build_username(username)
            proxies.append(f"http://{username}:{password}@{proxy_address}:{port}")
        else:
            proxies.append(f"http://{proxy_address}:{port}")
    
    Log.Info(f"Loaded {len(proxies)} Webshare residential proxies")
    
    return proxies


def test_proxy(proxy: str) -> Optional[list]:
    """
    Checks whether a proxy works by doing the IP info lookup through it.
    
    @param proxy: Proxy URL to test.
    @return:      IP info if the proxy works, otherwise None.
    """
    session = requests.Session(impersonate="chrome133a")
    session.headers = Headers.DEFAULT
    session.proxies = {"all": proxy}
    
    return IP_Info.fetch_info(session, fallback=False)


def find_working_proxy(candidates: list) -> tuple[Optional[str], Optional[list]]:
    """
    Tries the given proxy candidates until one works.
    
    A proxy counts as working when the IP info lookup through it succeeds.
    The ip_info fetched during the test is returned so it isn't fetched again.
    
    @param candidates: Proxy URLs to try, in order.
    @return:           (proxy, ip_info), or (None, None) if none worked.
    """
    attempts: int = min(MAX_PROXY_ATTEMPTS, len(candidates))
    
    for index, proxy in enumerate(candidates[:attempts], start=1):
        Log.Info(f"[{index}/{attempts}] Trying {proxy}")
        
        ip_info: Optional[list] = test_proxy(proxy)
        
        if ip_info is not None:
            Log.Success(f"Working proxy found: {proxy} -> {ip_info}")
            return proxy, ip_info
    
    return None, None


def run_worker(worker_id: int, prompts: list, candidates: list) -> list:
    """
    Worker thread: picks its own working proxy, then keeps one ChatGPT session
    (own cookies, tokens, challenges) and asks it all of the given prompts
    sequentially.
    
    If the session gets flagged ("Unusual activity"), the worker stops
    immediately and reports the prompts it never got to.
    
    @param worker_id:  Index of the worker, only used for logging.
    @param prompts:    Prompts assigned to this worker.
    @param candidates: Proxy URLs to try; this worker picks its own from them.
    @return:           List of (prompt, answer, skipped) results.
    """
    current_thread().name = f"worker-{worker_id}"
    
    sleep(uniform(0, JITTER_SECONDS))
    
    results: list = []
    chatgpt: Optional[ChatGPT] = None
    
    proxy, ip_info = find_working_proxy(candidates)
    
    if proxy is None or ip_info is None:
        Log.Error(f"Worker {worker_id}: no working proxy from {len(candidates)} candidate(s), skipping {len(prompts)} prompt(s)")
        return [(prompt, None, True) for prompt in prompts]
    
    Log.Info(f"Worker {worker_id}: using own proxy {proxy}")
    
    for index, prompt in enumerate(prompts):
        try:
            if chatgpt is None:
                chatgpt = ChatGPT(proxy=proxy, ip_info=ip_info)
                Log.Info(f"Worker {worker_id}: own session primed (own cookies, tokens, PoW, turnstile)")
            
            answer: Optional[str] = chatgpt.ask_question(prompt)
            results.append((prompt, answer, False))
        
        except FlaggedError as e:
            Log.Error(f"Worker {worker_id}: session flagged ({e}), terminating after {index} prompt(s)")
            results.append((prompt, None, False))
            
            for skipped in prompts[index + 1:]:
                results.append((skipped, None, True))
            
            return results
        
        except Exception as e:
            Log.Error(f"Worker {worker_id}: request failed for {prompt!r}: {e}")
            results.append((prompt, None, False))
        
        sleep(uniform(*PER_PROMPT_DELAY_SECONDS))
    
    return results


def main() -> None:
    prompts = load_prompts(JSONL_FILE)
    Log.Info(f"Loaded {len(prompts)} prompts, running {PARALLEL_CALLS} workers in parallel")
    
    proxies: list = load_proxies()
    
    if not proxies:
        Log.Error("Could not load any Webshare proxies, aborting")
        exit(1)
    
    # Give each worker its own slice of the proxy list to pick from, so each
    # worker ends up on a different proxy.
    proxy_slices: list = [proxies[i::PARALLEL_CALLS] for i in range(PARALLEL_CALLS)]
    
    # Split the prompts into one contiguous chunk per worker, so each worker
    # reuses its own ChatGPT session for its whole chunk.
    chunks: list = [prompts[i::PARALLEL_CALLS] for i in range(PARALLEL_CALLS)]
    
    done: int = 0
    
    with open(OUTPUT_FILE, "w", encoding="utf-8") as output, \
         ThreadPoolExecutor(max_workers=PARALLEL_CALLS) as executor:
        
        futures = {
            executor.submit(run_worker, worker_id, chunks[worker_id], proxy_slices[worker_id]): worker_id
            for worker_id in range(PARALLEL_CALLS)
        }
        
        for future in as_completed(futures):
            for prompt, answer, skipped in future.result():
                done += 1
                
                output.write(json.dumps({"prompt": prompt, "answer": answer, "skipped": skipped}, ensure_ascii=False) + "\n")
                output.flush()
                
                if skipped:
                    Log.Info(f"[{done}/{len(prompts)}] skipped (session flagged): {prompt}")
                else:
                    Log.Success(f"[{done}/{len(prompts)}] answered: {prompt}")


if __name__ == "__main__":
    main()
