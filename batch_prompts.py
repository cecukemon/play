import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from random import shuffle, uniform
from time import sleep
from typing import Optional

from curl_cffi import requests

from wrapper import ChatGPT, FlaggedError, Headers, IP_Info, Log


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


def run_worker(worker_id: int, prompts: list, proxy: str, ip_info: list) -> list:
    """
    Worker thread: keeps one ChatGPT session (own cookies, tokens, challenges)
    and asks it all of the given prompts sequentially.
    
    If the session gets flagged ("Unusual activity"), the worker stops
    immediately and reports the prompts it never got to.
    
    @param worker_id: Index of the worker, only used for logging.
    @param prompts:   Prompts assigned to this worker.
    @param proxy:     Working proxy shared by all workers.
    @param ip_info:   Pre-fetched IP info shared by all workers.
    @return:          List of (prompt, answer, skipped) results.
    """
    sleep(uniform(0, JITTER_SECONDS))
    
    results: list = []
    chatgpt: Optional[ChatGPT] = None
    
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
    
    return results


def main() -> None:
    prompts = load_prompts(JSONL_FILE)
    Log.Info(f"Loaded {len(prompts)} prompts, running {PARALLEL_CALLS} workers in parallel")
    
    proxy, ip_info = find_working_proxy()
    
    if proxy is None or ip_info is None:
        Log.Error("Could not find a working proxy, aborting")
        exit(1)
    
    # Split the prompts into one contiguous chunk per worker, so each worker
    # reuses its own ChatGPT session for its whole chunk.
    chunks: list = [prompts[i::PARALLEL_CALLS] for i in range(PARALLEL_CALLS)]
    
    done: int = 0
    
    with open(OUTPUT_FILE, "w", encoding="utf-8") as output, \
         ThreadPoolExecutor(max_workers=PARALLEL_CALLS) as executor:
        
        futures = {
            executor.submit(run_worker, worker_id, chunk, proxy, ip_info): worker_id
            for worker_id, chunk in enumerate(chunks)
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
