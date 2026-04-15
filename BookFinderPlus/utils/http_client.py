import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from utils.cache import default_cache


_SESSION = requests.Session()
_RETRY = Retry(
    total=2,
    backoff_factor=0.25,
    status_forcelist=(429, 500, 502, 503, 504),
    allowed_methods=frozenset(["GET"]),
)
_ADAPTER = HTTPAdapter(pool_connections=32, pool_maxsize=32, max_retries=_RETRY)
_SESSION.mount("http://", _ADAPTER)
_SESSION.mount("https://", _ADAPTER)


def _freeze_params(params):
    if not params:
        return ""
    if isinstance(params, dict):
        return tuple(sorted((str(k), str(v)) for k, v in params.items()))
    return str(params)


def _cache_key(prefix, url, params=None, headers=None):
    header_key = tuple(sorted((str(k), str(v)) for k, v in (headers or {}).items()))
    return (prefix, url, _freeze_params(params), header_key)


def get_json(url, params=None, headers=None, timeout=8, cache_ttl=0):
    key = _cache_key("json", url, params, headers)
    if cache_ttl:
        cached = default_cache.get(key)
        if cached is not None:
            return cached

    try:
        response = _SESSION.get(url, params=params, headers=headers, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
    except Exception:
        return {}

    if cache_ttl:
        default_cache.set(key, payload, ttl=cache_ttl)
    return payload


def get_text(url, params=None, headers=None, timeout=8, cache_ttl=0):
    key = _cache_key("text", url, params, headers)
    if cache_ttl:
        cached = default_cache.get(key)
        if cached is not None:
            return cached

    try:
        response = _SESSION.get(url, params=params, headers=headers, timeout=timeout)
        response.raise_for_status()
        text = response.text
    except Exception:
        return None

    if cache_ttl:
        default_cache.set(key, text, ttl=cache_ttl)
    return text
