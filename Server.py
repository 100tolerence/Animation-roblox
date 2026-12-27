"""Patounes Pop : sert la page et relaie les API publiques de Roblox (aucun cookie, aucune clé)."""
import gzip, json, os, re, time, urllib.error, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = {}  # pseudo -> (heure, réponse)


class Erreur(Exception):
    pass


def fetch(url, data=None):
    headers = {"User-Agent": "Mozilla/5.0 PatounesPop", "Accept-Encoding": "gzip"}
    if data is not None:
        data = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    for essai in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data, headers), timeout=20) as r:
                body = r.read()
            return gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body
        except urllib.error.HTTPError as e:
            if e.code == 429 and essai < 2:
                time.sleep(2 * (essai + 1))
                continue
            raise


def api(url, data=None):
    return json.loads(fetch(url, data))


def cdn(h):
    """Télécharge un fichier rbxcdn à partir de son hash (teste le serveur calculé, puis les 7 autres)."""
    if not re.fullmatch(r"[A-Za-z0-9_.-]{8,200}", h):
        raise Erreur("Hash invalide")
    n = 31
    for c in h[:38]:
        n ^= ord(c)
    last = None
    for i in [n % 8] + [i for i in range(8) if i != n % 8]:
        try:
            return fetch(f"https://t{i}.rbxcdn.com/{h}")
        except urllib.error.URLError as e:
            last = e
    raise last


def avatar(pseudo):
    hit = CACHE.get(pseudo.lower())
    if hit and time.time() - hit[0] < 120:
        return hit[1]
    found = api("https://users.roblox.com/v1/usernames/users",
                {"usernames": [pseudo], "excludeBannedUsers": False})["data"]
    if not found:
        raise Erreur("Ce pseudo n'existe pas")
    uid = found[0]["id"]

    for _ in range(12):
        thumb = api(f"https://thumbnails.roblox.com/v1/users/avatar-3d?userId={uid}")
        if thumb.get("state") == "Completed" and thumb.get("imageUrl"):
            break
        time.sleep(1.5)
    else:
        raise Erreur("Roblox n'a pas généré le modèle 3D, réessaie dans une minute")

    url = urllib.parse.urlparse(thumb["imageUrl"])
    if url.scheme != "https" or not (url.hostname or "").endswith(".rbxcdn.com"):
        raise Erreur("Adresse inattendue renvoyée par Roblox")
    info = json.loads(fetch(thumb["imageUrl"]))

    try:
        rig = api(f"https://avatar.roblox.com/v1/users/{uid}/avatar").get("playerAvatarType", "?")
    except Exception:
        rig = "?"

    result = {
        "name": found[0]["name"], "rig": rig,
        "camera": info.get("camera"), "aabb": info.get("aabb"),
        "obj": cdn(info["obj"]).decode("utf-8", "replace"),
        "mtl": cdn(info["mtl"]).decode("utf-8", "replace"),
    }
    if len(CACHE) > 30:
        CACHE.clear()
    CACHE[pseudo.lower()] = (time.time(), result)
    return result


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, kind, cache="no-store"):
        zipped = "gzip" in self.headers.get("Accept-Encoding", "") and not kind.startswith("image")
        if zipped:
            body = gzip.compress(body, 5)
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        if zipped:
            self.send_header("Content-Encoding", "gzip")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_json(self, code, value):
        self.send(code, json.dumps(value).encode(), "application/json; charset=utf-8")

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(url.query)
        try:
            if url.path == "/":
                with open(os.path.join(HERE, "index.html"), "rb") as f:
                    self.send(200, f.read(), "text/html; charset=utf-8")
            elif url.path == "/api/avatar":
                pseudo = query.get("u", [""])[0].strip().lstrip("@")
                if not re.fullmatch(r"[A-Za-z0-9_]{3,20}", pseudo):
                    raise Erreur("Pseudo invalide")
                self.send_json(200, avatar(pseudo))
            elif url.path == "/api/tex":
                data = cdn(query.get("h", [""])[0])
                kind = "image/jpeg" if data[:2] == b"\xff\xd8" else "image/png"
                self.send(200, data, kind, "public, max-age=86400")
            else:
                self.send_json(404, {"error": "Page introuvable"})
        except Erreur as e:
            self.send_json(400, {"error": str(e)})
        except urllib.error.HTTPError as e:
            print("Roblox", e.code, e.url)
            self.send_json(502, {"error": f"Roblox a répondu {e.code}, réessaie dans un instant"})
        except Exception as e:
            print(repr(e))
            self.send_json(500, {"error": "Erreur serveur : regarde les logs Render"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    print(f"Patounes Pop sur le port {port}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
