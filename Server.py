"""Patounes Pop : sert la page et relaie les API publiques de Roblox (clé API Open Cloud dans ROBLOX_API_KEY, jamais de cookie)."""
import gzip, json, os, re, threading, time, urllib.error, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = {}  # pseudo -> (heure, réponse)
CLE = os.environ.get("ROBLOX_API_KEY", "").strip()  # permission : thumbnails, read


class Erreur(Exception):
    pass


# Relais public RoProxy, utilisé seulement si Roblox refuse le serveur (403/429).
# Seuls le pseudo ou l'ID y passent. RELAIS=0 dans Render pour le désactiver.
RELAIS = os.environ.get("RELAIS", "1") != "0"
AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"


def fetch(url, data=None, cle=None):
    headers = {"User-Agent": AGENT, "Accept": "application/json, */*", "Accept-Encoding": "gzip"}
    if data is not None:
        data = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    urls = [url]
    host = urllib.parse.urlparse(url).hostname or ""
    if RELAIS and not cle and host.endswith(".roblox.com"):  # la clé ne part jamais vers un relais
        urls.append(url.replace(".roblox.com", ".roproxy.com", 1))
    refus = []
    for u in urls:
        h = urllib.parse.urlparse(u).hostname
        for essai in range(3):
            try:
                requete = urllib.request.Request(u, data, headers)
                if cle:
                    requete.add_unredirected_header("x-api-key", cle)
                with urllib.request.urlopen(requete, timeout=20) as r:
                    body = r.read()
                return gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body
            except urllib.error.HTTPError as e:
                if e.code == 429 and essai < 2:
                    time.sleep(2 * (essai + 1))
                    continue
                print("Refus", e.code, u)
                refus.append(f"{h} a répondu {e.code}")
            except OSError as e:
                print("Échec", u, repr(e))
                refus.append(f"{h} injoignable")
            break
    raise Erreur(", ".join(refus))


def api(url, data=None, cle=None):
    return json.loads(fetch(url, data, cle))


def etape(nom, fonction, *args):
    try:
        return fonction(*args)
    except Erreur as e:
        raise Erreur(f"{nom} : {e}")


def cdn(h):
    """Télécharge un fichier rbxcdn à partir de son hash (teste le serveur calculé, puis les 7 autres)."""
    if not re.fullmatch(r"[A-Za-z0-9_.-]{8,200}", h):
        raise Erreur("Hash invalide")
    n = 31
    for c in h[:38]:
        n ^= ord(c)
    for i in [n % 8] + [i for i in range(8) if i != n % 8]:
        try:
            return fetch(f"https://t{i}.rbxcdn.com/{h}")
        except Erreur as e:
            last = e
    raise last


def avatar(qui):
    hit = CACHE.get(qui.lower())
    if hit and time.time() - hit[0] < 120:
        return hit[1]

    if qui.isdigit() and len(qui) >= 5:  # ID utilisateur
        uid = int(qui)
        try:
            name = api(f"https://users.roblox.com/v1/users/{uid}")["name"]
        except Exception:
            name = qui
    else:
        found = etape("Recherche du pseudo", api, "https://users.roblox.com/v1/usernames/users",
                      {"usernames": [qui], "excludeBannedUsers": False})["data"]
        if not found:
            raise Erreur("Ce pseudo n'existe pas")
        uid, name = found[0]["id"], found[0]["name"]

    if not CLE:
        raise Erreur("Il manque la clé Roblox : ajoute ROBLOX_API_KEY dans Render, onglet Environment")
    try:
        rig = api(f"https://avatar.roblox.com/v1/users/{uid}/avatar").get("playerAvatarType")
    except Exception:
        rig = None
    if rig == "R6":
        raise Erreur(f"{name} est en R6 : l'emote est disponible uniquement en R15")
    if rig != "R15":
        raise Erreur("Impossible de vérifier que l'avatar est en R15, réessaie")
    for _ in range(12):
        try:
            thumb = api(f"https://thumbnails.roblox.com/v1/users/avatar-3d?userId={uid}", cle=CLE)
        except Erreur as e:
            conseil = ""
            if "401" in str(e) or "403" in str(e):
                conseil = ". Clé refusée : vérifie la permission thumbnails read et les IP autorisées (0.0.0.0/0)"
            raise Erreur(f"Demande du modèle 3D : {e}{conseil}")
        if thumb.get("state") == "Completed" and thumb.get("imageUrl"):
            break
        time.sleep(1.5)
    else:
        raise Erreur(f"Modèle 3D non disponible (état : {thumb.get('state')}), réessaie dans une minute")

    url = urllib.parse.urlparse(thumb["imageUrl"])
    if url.scheme != "https" or not (url.hostname or "").endswith(".rbxcdn.com"):
        raise Erreur("Adresse inattendue renvoyée par Roblox")
    info = json.loads(etape("Fiche du modèle", fetch, thumb["imageUrl"]))

    result = {
        "name": name, "rig": rig,
        "camera": info.get("camera"), "aabb": info.get("aabb"),
        "obj": etape("Téléchargement du modèle", cdn, info["obj"]).decode("utf-8", "replace"),
        "mtl": etape("Téléchargement des matériaux", cdn, info["mtl"]).decode("utf-8", "replace"),
    }
    if len(CACHE) > 30:
        CACHE.clear()
    CACHE[qui.lower()] = (time.time(), result)
    return result


FICHIER = os.path.join(HERE, "etat.json")
VERROU = threading.Lock()


def lire_etat():
    try:
        with open(FICHIER, encoding="utf-8") as f:
            d = json.load(f)
            return {"u": d["u"], "play": d.get("play", 0), "e": d.get("e", 0), "v": int(time.time() * 1000), "data": None}
    except Exception:
        return {"u": os.environ.get("PSEUDO", ""), "v": 1, "play": 0, "e": 0, "data": None}


ETAT = lire_etat()  # avatar affiché chez tout le monde


def choisir(pseudo, si_vide=False):
    if not re.fullmatch(r"[A-Za-z0-9_]{3,20}", pseudo):
        raise Erreur("Pseudo ou ID invalide")
    if not (si_vide and ETAT["u"]):
        data = avatar(pseudo)  # refuse le R6 : l'avatar actuel reste alors en place
        with VERROU:
            ETAT.update(u=pseudo, v=int(time.time() * 1000), data=data)
            try:
                with open(FICHIER, "w", encoding="utf-8") as f:
                    json.dump({"u": pseudo, "play": ETAT["play"], "e": ETAT["e"]}, f)
            except OSError as e:
                print("Sauvegarde impossible", e)


def etat_public():
    return {"u": ETAT["u"], "v": ETAT["v"], "play": ETAT["play"], "e": ETAT["e"], "now": time.time()}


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

    def do_POST(self):
        try:
            taille = int(self.headers.get("Content-Length", 0))
            if self.path != "/api/etat" or not 0 < taille < 500:
                raise Erreur("Demande invalide")
            corps = json.loads(self.rfile.read(taille))
            if "play" in corps:
                with VERROU:
                    if corps.get("e") in (0, 1):
                        ETAT["e"] = corps["e"]
                    ETAT["play"] = time.time() if corps["play"] else 0
                    try:
                        with open(FICHIER, "w", encoding="utf-8") as f:
                            json.dump({"u": ETAT["u"], "play": ETAT["play"], "e": ETAT["e"]}, f)
                    except OSError as e:
                        print("Sauvegarde impossible", e)
            else:
                choisir(str(corps.get("u", "")).strip().lstrip("@"), bool(corps.get("si_vide")))
            self.send_json(200, etat_public())
        except Erreur as e:
            self.send_json(400, {"error": str(e)})
        except Exception as e:
            print(repr(e))
            self.send_json(500, {"error": "Erreur serveur : regarde les logs Render"})

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(url.query)
        try:
            if url.path == "/":
                with open(os.path.join(HERE, "index.html"), "rb") as f:
                    self.send(200, f.read(), "text/html; charset=utf-8")
            elif url.path == "/api/etat":
                self.send_json(200, etat_public())
            elif url.path == "/api/actif":
                if not ETAT["u"]:
                    raise Erreur("Aucun avatar choisi")
                if not ETAT["data"]:
                    ETAT["data"] = avatar(ETAT["u"])
                self.send_json(200, ETAT["data"])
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
