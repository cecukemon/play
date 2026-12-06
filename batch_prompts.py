import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from random import uniform
from time import sleep
from typing import Optional

from curl_cffi import requests

from wrapper import ChatGPT, Headers, IP_Info, Log


JSONL_FILE: str = "restaurant_prompts.jsonl"
OUTPUT_FILE: str = "restaurant_answers.jsonl"
PARALLEL_CALLS: int = 4
JITTER_SECONDS: float = 5.0  # max random delay before a call starts
PROXY: Optional[str] = "http://181.232.191.248:999"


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


def fetch_ip_info() -> Optional[list]:
    """
    Fetches the IP info once, using the same session setup as ChatGPT.
    
    No fallback values: if the proxy is dead, this returns None so the batch
    can abort instead of running with bogus IP info.
    
    @return: [ip, city, region, lat, lng, timezone] for the current proxy,
             or None if the lookup failed.
    """
    session = requests.Session(impersonate="chrome133a")
    session.headers = Headers.DEFAULT
    
    if PROXY:
        session.proxies = {"all": PROXY}
    
    return IP_Info.fetch_info(session, fallback=False)


def ask(prompt: str, ip_info: Optional[list] = None) -> Optional[str]:
    """
    Asks a single prompt with its own ChatGPT session.
    
    One instance per call keeps the parallel calls isolated from each other.
    The shared ip_info is passed in so it isn't fetched again per call.
    A random jitter before the request avoids all calls starting at once.
    
    @param prompt:  Prompt to send.
    @param ip_info: Pre-fetched IP info shared by all calls.
    @return:        Answer, or None if the request failed.
    """
    sleep(uniform(0, JITTER_SECONDS))
    
    try:
        return ChatGPT(proxy=PROXY, ip_info=ip_info).ask_question(prompt)
    except Exception as e:
        Log.Error(f"Request failed for {prompt!r}: {e}")
        return None


def main() -> None:
    prompts = load_prompts(JSONL_FILE)
    Log.Info(f"Loaded {len(prompts)} prompts, running up to {PARALLEL_CALLS} in parallel")
    
    ip_info: Optional[list] = fetch_ip_info()
    
    if ip_info is None:
        Log.Error(f"Could not fetch IP info through proxy {PROXY!r} - the proxy seems to be dead or unreachable, aborting")
        exit(1)
    
    Log.Success(f"IP info fetched once and shared by all calls: {ip_info}")
    
    done: int = 0
    
    with open(OUTPUT_FILE, "w", encoding="utf-8") as output, \
         ThreadPoolExecutor(max_workers=PARALLEL_CALLS) as executor:
        
        futures = {executor.submit(ask, prompt, ip_info): prompt for prompt in prompts}
        
        for future in as_completed(futures):
            prompt: str = futures[future]
            answer: Optional[str] = future.result()
            done += 1
            
            output.write(json.dumps({"prompt": prompt, "answer": answer}, ensure_ascii=False) + "\n")
            output.flush()
            
            Log.Success(f"[{done}/{len(prompts)}] answered: {prompt}")


if __name__ == "__main__":
    main()
