from typing      import Optional
from datetime    import datetime
from colorama    import Fore
from threading   import Lock, current_thread
from time        import time
from os          import getenv
import re


# Console output is also appended to this file (plain text, no ANSI colours).
# Override with the LOG_FILE environment variable.
LOG_FILE: str = getenv("LOG_FILE", "run.log")


class Log:
    """
    Logging class to log text better in console.
    """
    
    colours: Optional[dict] = {
        'SUCCESS': Fore.LIGHTGREEN_EX,
        'ERROR': Fore.LIGHTRED_EX,
        'INFO': Fore.LIGHTWHITE_EX
    }
    
    lock = Lock()
    
    ansi_pattern = re.compile(r"\x1b\[[0-9;]*m")
    
    @staticmethod
    def _log_to_file(level: str, message: str, thread: Optional[str] = None) -> None:
        """
        Appends a plain (colour-free) log line to LOG_FILE.
        
        File logging must never break the console logging, so any error while
        writing (e.g. permissions) is silently ignored.
        
        :param level:   Log level (SUCCESS, ERROR, INFO)
        :param message: Message to write
        :param thread:  Optional thread name to include in the line
        """
        try:
            timestamp: str = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            plain: str = Log.ansi_pattern.sub("", str(message))
            thread_part: str = f"[{thread}] " if thread else ""
            
            with open(LOG_FILE, "a", encoding="utf-8") as file:
                file.write(f"{timestamp} {level} {thread_part}{plain}\n")
        
        except Exception:
            pass
    
    @staticmethod
    def _log(level, prefix, message, thread: Optional[str] = None) -> Optional[None]:
        """
        Private log function to build the payload to print.
        
        :param level: Just not used, only a filler
        :param prefix: Prefix to indicate if its Success, Error or Info
        :param message: Message to Log
        :param thread: Optional thread name to show in the line
        """
        
        timestamp: Optional[int] = datetime.fromtimestamp(time()).strftime("%H:%M:%S.%f")[:-3]
        
        thread_label: str = f"{Fore.LIGHTBLUE_EX}[{thread}]{Fore.RESET} " if thread else ""
        
        log_message = (
            f"{Fore.LIGHTBLACK_EX}[{Fore.MAGENTA}{timestamp}{Fore.RESET}{Fore.LIGHTBLACK_EX}]{Fore.RESET} "
            f"{thread_label}{prefix} {message}"
        )
        
        with Log.lock:
            print(log_message)
            Log._log_to_file(level, message, thread)

    @staticmethod
    def Success(message, prefix="[+]", color=colours['SUCCESS']) -> Optional[None]:
        """
        Logging a Success message, including the name of the logging thread.
        """
        Log._log("SUCCESS", f"{color}{prefix}{Fore.RESET}", message, thread=current_thread().name)

    @staticmethod
    def Error(message, prefix="[!]", color=colours['ERROR']) -> Optional[None]:
        """
        Logging an Error Message, including the name of the logging thread.
        """
        Log._log("ERROR", f"{color}{prefix}{Fore.RESET}", message, thread=current_thread().name)

    @staticmethod
    def Info(message, prefix="[!]", color=colours['INFO']) -> Optional[None]:
        """
        Logging an Info Message, including the name of the logging thread.
        """
        Log._log("INFO", f"{color}{prefix}{Fore.RESET}", message, thread=current_thread().name)
