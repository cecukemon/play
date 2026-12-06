import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from random import shuffle, uniform
from time import sleep
from typing import Optional

from curl_cffi import requests

from wrapper import ChatGPT, Headers, IP_Info, Log


JSONL_FILE: str = "restaurant_prompts.jsonl"
OUTPUT_FILE: str = "restaurant_answers.jsonl"
PARALLEL_CALLS: int = 4
JITTER_SECONDS: float = 5.0  # max random delay before a call starts
PROXY_LIST_URL: str = "https://raw.githubusercontent.com/iplocate/free-proxy-list/main/all-proxies.txt"
MAX_PROXY_ATTEMPTS: int = 30  # how many random proxies to try before giving up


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


def load_proxies() -> list:
    """
    Downloads the free proxy list and returns shuffled http(s) proxies.
    
    @return: Shuffled list of unique http(s) proxy URLs.
    """
    try:
        response = requests.get(PROXY_LIST_URL, timeout=15)
        response.raise_for_status()
    except Exception as e:
        Log.Error(f"Could not fetch the proxy list: {e}")
        return []
    
    proxies: list = []
    
    for line in response.text.splitlines():
        line = line.strip()
        
        if not line or line.startswith("#") or line.startswith(("socks4://", "socks5://")):
            continue
        
        if not line.startswith(("http://", "https://")):
            line = "http://" + line
        
        proxies.append(line)
    
    proxies = list(dict.fromkeys(proxies))
    shuffle(proxies)
    
    Log.Info(f"Loaded {len(proxies)} http proxies")
    
    return proxies


def find_working_proxy() -> tuple[Optional[str], Optional[list]]:
    """
    Tries random http proxies from the free proxy list until one works.
    
    A proxy counts as working when the IP info lookup through it succeeds.
    The ip_info fetched during the test is returned so it isn't fetched again.
    
    @return: (proxy, ip_info), or (None, None) if none worked.
    """
    proxies: list = load_proxies()
    
    if not proxies:
        return None, None
    
    attempts: int = min(MAX_PROXY_ATTEMPTS, len(proxies))
    Log.Info(f"Trying up to {attempts} random http proxies")
    
    for index, proxy in enumerate(proxies[:attempts], start=1):
        Log.Info(f"[{index}/{attempts}] Trying {proxy}")
        
        session = requests.Session(impersonate="chrome133a")
        session.headers = Headers.DEFAULT
        session.proxies = {"all": proxy}
        
        ip_info: Optional[list] = IP_Info.fetch_info(session, fallback=False)
        
        if ip_info is not None:
            Log.Success(f"Working proxy found: {proxy} -> {ip_info}")
            return proxy, ip_info
    
    return None, None


def ask(prompt: str, proxy: str, ip_info: list) -> Optional[str]:
    """
    Asks a single prompt with its own ChatGPT session.
    
    One instance per call keeps the parallel calls isolated from each other.
    The shared proxy and ip_info are passed in so they aren't looked up per call.
    A random jitter before the request avoids all calls starting at once.
    
    @param prompt:  Prompt to send.
    @param proxy:   Working proxy shared by all calls.
    @param ip_info: Pre-fetched IP info shared by all calls.
    @return:        Answer, or None if the request failed.
    """
    sleep(uniform(0, JITTER_SECONDS))
    
    try:
        return ChatGPT(proxy=proxy, ip_info=ip_info).ask_question(prompt)
    except Exception as e:
        Log.Error(f"Request failed for {prompt!r}: {e}")
        return None


def main() -> None:
    prompts = load_prompts(JSONL_FILE)
    Log.Info(f"Loaded {len(prompts)} prompts, running up to {PARALLEL_CALLS} in parallel")
    
    proxy, ip_info = find_working_proxy()
    
    if proxy is None or ip_info is None:
        Log.Error("Could not find a working proxy, aborting")
        exit(1)
    
    # Prime the shared state once: cookies, sentinel tokens, proof of work and
    # turnstile token. Every ChatGPT instance below reuses it.
    ChatGPT(proxy=proxy, ip_info=ip_info)
    
    done: int = 0
    
    with open(OUTPUT_FILE, "w", encoding="utf-8") as output, \
         ThreadPoolExecutor(max_workers=PARALLEL_CALLS) as executor:
        
        futures = {executor.submit(ask, prompt, proxy, ip_info): prompt for prompt in prompts}
        
        for future in as_completed(futures):
            prompt: str = futures[future]
            answer: Optional[str] = future.result()
            done += 1
            
            output.write(json.dumps({"prompt": prompt, "answer": answer}, ensure_ascii=False) + "\n")
            output.flush()
            
            Log.Success(f"[{done}/{len(prompts)}] answered: {prompt}")


if __name__ == "__main__":
    main()
