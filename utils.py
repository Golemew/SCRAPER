import time
import functools

def safe_print(msg):
    print("\n" + "="*60)
    print(msg)
    print("="*60 + "\n")


def retry(attempts=5, delay=1):
    """Retry decorator for API calls."""
    def wrapper(fn):
        @functools.wraps(fn)
        def inner(*args, **kwargs):
            for i in range(attempts):
                try:
                    return fn(*args, **kwargs)
                except Exception as e:
                    print(f"[Retry {i+1}/{attempts}] Error: {e}")
                    time.sleep(delay)
            print("Max retries reached. Skipping this request.")
            return None
        return inner
    return wrapper
