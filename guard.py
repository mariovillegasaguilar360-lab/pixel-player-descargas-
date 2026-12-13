"""Validación de enlaces: solo sitios permitidos, nunca direcciones internas."""
import ipaddress, os, socket
from urllib.parse import urlparse

# YouTube / YouTube Music are enabled for yt-dlp extraction.
# Use only content you are authorized to download.
DEFAULT_HOSTS = "archive.org,jamendo.com,music.youtube.com,youtube.com,youtu.be,youtube-nocookie.com"
ALLOWED = [h.strip().lower() for h in os.getenv("ALLOWED_HOSTS", DEFAULT_HOSTS).split(",") if h.strip()]
AUDIO_EXT = (".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wav")


def host_allowed(host: str) -> bool:
    host = (host or "").lower().rstrip(".")
    return any(host == h or host.endswith("." + h) for h in ALLOWED)


def is_public_host(host: str) -> bool:
    """Rechaza IP literales y nombres que resuelven a redes privadas/locales."""
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return False
    return bool(infos) and all(ipaddress.ip_address(i[4][0]).is_global for i in infos)


def check_url(url: str, resolve: bool = True) -> str:
    """Devuelve el enlace limpio o lanza ValueError con el motivo."""
    u = urlparse((url or "").strip())
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError("El enlace debe empezar con http:// o https://")
    if u.username or u.password:
        raise ValueError("Enlace no válido")
    if not host_allowed(u.hostname):
        raise ValueError("Ese sitio no está en la lista de permitidos: " + ", ".join(ALLOWED))
    if resolve and not is_public_host(u.hostname):
        raise ValueError("Dirección no permitida")
    return u.geturl()


def is_direct_audio(url: str) -> bool:
    return urlparse(url).path.lower().endswith(AUDIO_EXT)
