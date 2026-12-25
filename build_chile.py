import concurrent.futures
import subprocess
import urllib.request

EPG_URL = "https://iptv-org.github.io/epg/guides/cl/mi.tv.xml"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

FUENTES = [
    ("https://iptv-org.github.io/iptv/countries/cl.m3u", False),
    ("https://raw.githubusercontent.com/Free-TV/IPTV/master/playlist.m3u8", True),
]


def descargar(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.read().decode("utf-8", errors="ignore").splitlines()
    except Exception as e:
        print(f"Error descargando {url}: {e}")
        return []


def recolectar_canales():
    vistos = set()
    canales = []
    for url, solo_chile in FUENTES:
        lineas = [l.strip() for l in descargar(url) if l.strip()]
        ext, hdrs = None, []
        for l in lineas:
            if l.startswith("#EXTINF:"):
                ext, hdrs = l, []
            elif l.startswith(("#EXTVLCOPT:", "#KODIPROP:")):
                hdrs.append(l)
            elif l.startswith("http") and ext:
                low_ext = ext.lower()
                if solo_chile and (
                    'group-title="chile"' not in low_ext
                    and 'tvg-country="cl"' not in low_ext
                    and '.cl"' not in low_ext
                ):
                    ext, hdrs = None, []
                    continue
                if l not in vistos:
                    vistos.add(l)
                    canales.append({"ext": ext, "hdrs": hdrs, "url": l})
                ext, hdrs = None, []
    return canales


def escribir_m3u(ruta, canales):
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(f'#EXTM3U url-tvg="{EPG_URL}"\n')
        for c in canales:
            f.write(f"{c['ext']}\n")
            for h in c["hdrs"]:
                f.write(f"{h}\n")
            f.write(f"{c['url']}\n")


def verificar(c):
    ua = USER_AGENT
    ref = ""
    for h in c["hdrs"]:
        if "http-user-agent=" in h:
            ua = h.split("http-user-agent=", 1)[1]
        elif "http-referrer=" in h:
            ref = h.split("http-referrer=", 1)[1]

    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-user_agent",
        ua,
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=codec_type",
        "-of",
        "csv=p=0",
        "-rw_timeout",
        "12000000",
        c["url"],
    ]
    if ref:
        cmd[3:3] = ["-referer", ref]

    try:
        res = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=15,
            text=True,
        )
        if res.returncode == 0 and "video" in res.stdout:
            print(f"[UP]   {c['ext'].split(',')[-1]}")
            return c
    except Exception:
        pass
    print(f"[DOWN] {c['ext'].split(',')[-1]}")
    return None


def main():
    canales = recolectar_canales()
    print(f"Total recolectados: {len(canales)}")
    escribir_m3u("chile_base.m3u", canales)

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        online = [c for c in ex.map(verificar, canales) if c]

    escribir_m3u("chile_100_online.m3u", online)
    print(f"Guardados {len(online)} canales 100% online.")


if __name__ == "__main__":
    main()
