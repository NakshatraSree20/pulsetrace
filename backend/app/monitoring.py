import ipaddress
import socket
from urllib.parse import urlsplit
from fastapi import HTTPException

def validate_monitor_url(value: str):
    parsed=urlsplit(value)
    if parsed.scheme not in {"http","https"} or not parsed.hostname or parsed.username or parsed.password:
        raise HTTPException(422,"Monitor URL must be an HTTP(S) endpoint without embedded credentials")
    try:
        addresses={ipaddress.ip_address(info[4][0]) for info in socket.getaddrinfo(
            parsed.hostname,parsed.port or (443 if parsed.scheme=="https" else 80),type=socket.SOCK_STREAM)}
    except OSError as exc:
        raise HTTPException(422,"Monitor host could not be resolved") from exc
    if not addresses or any(not address.is_global for address in addresses):
        raise HTTPException(422,"Monitor URL must resolve only to public IP addresses")
