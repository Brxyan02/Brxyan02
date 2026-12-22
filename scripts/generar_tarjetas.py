import base64
import collections
import json
import os
import pathlib
import urllib.request

USUARIO = os.environ.get("GITHUB_REPOSITORY_OWNER", "Brxyan02")
EXCLUIR_REPOS = {"to_final"}
EXCLUIR_LENGUAJES = {"Shell", "Dockerfile", "CMake", "HTML", "CSS", "Makefile"}
RAIZ = pathlib.Path(__file__).resolve().parent.parent
SALIDA = pathlib.Path(os.environ.get("SALIDA", RAIZ / "dist"))
ANCHO = 820

CONSULTA = """query($u:String!){user(login:$u){
  contributionsCollection{totalCommitContributions totalPullRequestContributions
    contributionCalendar{totalContributions weeks{firstDay contributionDays{contributionCount}}}}
  repositories(privacy:PUBLIC,ownerAffiliations:OWNER,isFork:false,first:100){totalCount
    nodes{name languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}}}"""


def consultar():
    cuerpo = json.dumps({"query": CONSULTA, "variables": {"u": USUARIO}}).encode()
    peticion = urllib.request.Request(
        "https://api.github.com/graphql", cuerpo,
        {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(peticion, timeout=30) as respuesta:
        datos = json.load(respuesta)
    if "errors" in datos:
        raise SystemExit(str(datos["errors"]))
    return datos["data"]["user"]


def resumir(usuario):
    contribuciones = usuario["contributionsCollection"]
    repos = usuario["repositories"]
    bytes_por_lenguaje = collections.Counter()
    for repo in repos["nodes"]:
        if repo["name"] in EXCLUIR_REPOS:
            continue
        for borde in repo["languages"]["edges"]:
            if borde["node"]["name"] not in EXCLUIR_LENGUAJES:
                bytes_por_lenguaje[borde["node"]["name"]] += borde["size"]
    total = sum(bytes_por_lenguaje.values()) or 1
    semanas = contribuciones["contributionCalendar"]["weeks"]
    return {
        "commits": contribuciones["totalCommitContributions"],
        "prs": contribuciones["totalPullRequestContributions"],
        "repos": repos["totalCount"],
        "total": contribuciones["contributionCalendar"]["totalContributions"],
        "lenguajes": [(n, b / total * 100) for n, b in bytes_por_lenguaje.most_common(5)],
        "semanas": [(s["firstDay"][5:], sum(d["contributionCount"] for d in s["contributionDays"])) for s in semanas],
    }


def estilo():
    fuente = base64.b64encode((RAIZ / "fuente.woff2").read_bytes()).decode()
    return f"""<style>
    @font-face {{ font-family: 'JB'; font-weight: 700; src: url(data:font/woff2;base64,{fuente}) format('woff2'); }}
    text {{ font-family: 'JB', monospace; font-weight: 700; }}
    .h {{ font-size: 18px; fill: #86efac; }} .k {{ font-size: 13px; fill: #6ee7a0; opacity: .8; }}
    .v {{ font-size: 30px; fill: #ecfdf5; }} .l {{ font-size: 14px; fill: #d1fae5; }} .p {{ font-size: 13px; fill: #86efac; }}
    .b {{ animation: crece 1.6s ease-out both; transform-origin: left; }}
    @keyframes crece {{ from {{ transform: scaleX(0); }} to {{ transform: scaleX(1); }} }}
    @media (prefers-reduced-motion: reduce) {{ .b {{ animation: none; }} }}
  </style>
  <defs><linearGradient id="f" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#020805"/><stop offset="1" stop-color="#06301a"/></linearGradient>
  <linearGradient id="g" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#16a34a"/><stop offset="1" stop-color="#86efac"/></linearGradient>
  <linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#22c55e" stop-opacity=".35"/><stop offset="1" stop-color="#22c55e" stop-opacity="0"/></linearGradient></defs>"""


def tarjeta_estadisticas(r):
    celdas = ""
    for i, (nombre, valor) in enumerate([("commits", r["commits"]), ("pull requests", r["prs"]),
                                         ("repos públicos", r["repos"]), ("contribuciones", r["total"])]):
        x, y = 36 + (i % 2) * 190, 92 + (i // 2) * 70
        celdas += f'<text class="v" x="{x}" y="{y}">{valor}</text><text class="k" x="{x}" y="{y + 20}">{nombre}</text>'
    barras = ""
    for i, (nombre, porcentaje) in enumerate(r["lenguajes"]):
        y = 78 + i * 32
        barras += (f'<text class="l" x="450" y="{y}">{nombre}</text>'
                   f'<text class="p" x="{ANCHO - 36}" y="{y}" text-anchor="end">{porcentaje:.0f}%</text>'
                   f'<rect x="450" y="{y + 7}" width="334" height="7" rx="3.5" fill="#064e2b" opacity=".6"/>'
                   f'<rect class="b" x="450" y="{y + 7}" width="{max(6, 334 * porcentaje / 100):.0f}" height="7" rx="3.5" fill="url(#g)"/>')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{ANCHO}" height="240" viewBox="0 0 {ANCHO} 240" role="img" aria-label="Estadísticas públicas de GitHub de {USUARIO}">
  {estilo()}
  <rect width="{ANCHO}" height="240" rx="12" fill="url(#f)" stroke="#16a34a" stroke-opacity=".45"/>
  <text class="h" x="36" y="40">&gt; estadisticas · último año</text>
  {celdas}
  <line x1="410" y1="30" x2="410" y2="210" stroke="#16a34a" stroke-opacity=".35"/>
  <text class="h" x="450" y="40">&gt; lenguajes</text>
  {barras}
</svg>"""


def tarjeta_actividad(r):
    semanas = r["semanas"]
    maximo = max(1, max(c for _, c in semanas))
    x0, x1, y0, y1 = 50, ANCHO - 36, 170, 60
    paso = (x1 - x0) / max(1, len(semanas) - 1)
    puntos = [(x0 + i * paso, y0 - (c / maximo) * (y0 - y1)) for i, (_, c) in enumerate(semanas)]
    linea = " ".join(f"{x:.1f},{y:.1f}" for x, y in puntos)
    area = f"{puntos[0][0]:.1f},{y0} {linea} {puntos[-1][0]:.1f},{y0}"
    rejilla = "".join(f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" stroke="#16a34a" stroke-opacity=".18"/>' for y in (60, 115, 170))
    marcas = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.6" fill="#d9ffe8"/>' for (x, y), (_, c) in zip(puntos, semanas) if c > 0)
    etiquetas = (f'<text class="k" x="{x0}" y="195">{semanas[0][0]}</text>'
                 f'<text class="k" x="{x1}" y="195" text-anchor="end">{semanas[-1][0]}</text>'
                 f'<text class="k" x="{x0 - 8}" y="64" text-anchor="end">{maximo}</text>'
                 f'<text class="k" x="{x0 - 8}" y="174" text-anchor="end">0</text>')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{ANCHO}" height="215" viewBox="0 0 {ANCHO} 215" role="img" aria-label="Contribuciones por semana del último año">
  {estilo()}
  <rect width="{ANCHO}" height="215" rx="12" fill="url(#f)" stroke="#16a34a" stroke-opacity=".45"/>
  <text class="h" x="36" y="36">&gt; actividad · contribuciones por semana</text>
  {rejilla}<polygon points="{area}" fill="url(#area)"/><polyline points="{linea}" fill="none" stroke="url(#g)" stroke-width="2.5" stroke-linejoin="round"/>{marcas}{etiquetas}
</svg>"""


def main():
    resumen = resumir(consultar())
    SALIDA.mkdir(parents=True, exist_ok=True)
    (SALIDA / "estadisticas.svg").write_text(tarjeta_estadisticas(resumen), encoding="utf-8")
    (SALIDA / "actividad.svg").write_text(tarjeta_actividad(resumen), encoding="utf-8")


main()
