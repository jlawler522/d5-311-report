import pandas as pd, altair as alt, json, pathlib, base64, math, io

D, OUT = "out_d5", "d5_report.html"
RED, RED_D, INK, MUT = "#9B1B30", "#6E0F20", "#1C1C1E", "#6B6B70"
NB = ["#2E6F73", "#B9741A", "#4A5D8A", "#7A5B8C", "#56713F"]
FONT = "Inter, -apple-system, Segoe UI, Helvetica, Arial, sans-serif"

v1 = pd.read_csv(f"{D}/v1_where_cases_sit.csv")
v2 = pd.read_csv(f"{D}/v2_handoffs.csv")
v3 = pd.read_csv(f"{D}/v3_repeat_reports.csv")
v3["first_report"] = pd.to_datetime(v3["first_report"], errors="coerce").dt.date.astype(str)
v3["last_report"]  = pd.to_datetime(v3["last_report"],  errors="coerce").dt.date.astype(str)
v3["years_apart"]  = (v3["span_days"] / 365).round(1)
v3["type"] = v3["type"].str.replace("_", " ", regex=False)

gj = json.load(open("data/council_districts.geojson"))
feat = [f for f in gj["features"] if f["properties"].get("DISTRICT") == 5][0]
g = feat["geometry"]
polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
rows, rid = [], 0
for poly in polys:
    for ring in poly:
        for i, pt in enumerate(ring):
            rows.append({"lon": pt[0], "lat": pt[1], "ring": rid, "o": i})
        rid += 1
bd = pd.DataFrame(rows)

lo0, lo1 = bd.lon.min(), bd.lon.max()
la0, la1 = bd.lat.min(), bd.lat.max()
px, py = (lo1-lo0)*.03, (la1-la0)*.03
lo0, lo1, la0, la1 = lo0-px, lo1+px, la0-py, la1+py
kx = math.cos(math.radians((la0+la1)/2))
H = 780
W = int(H * ((lo1-lo0)*kx) / (la1-la0))

X = alt.X("lon:Q", title=None, scale=alt.Scale(domain=[lo0, lo1], nice=False),
          axis=alt.Axis(labels=False, ticks=False, grid=False, domain=False))
Y = alt.Y("lat:Q", title=None, scale=alt.Scale(domain=[la0, la1], nice=False),
          axis=alt.Axis(labels=False, ticks=False, grid=False, domain=False))

outline = (alt.Chart(bd).mark_line(color="#C4C7CC", strokeWidth=1.4)
           .encode(x=X, y=Y, detail="ring:N", order="o:Q"))

logo_tag = ""
p = pathlib.Path("logo.png")
if p.exists():
    try:
        from PIL import Image
        im = Image.open(p).convert("RGBA")
        bb = im.getchannel("A").getbbox()
        if bb: im = im.crop(bb)
        buf = io.BytesIO(); im.save(buf, "PNG")
        b64 = base64.b64encode(buf.getvalue()).decode()
    except Exception:
        b64 = base64.b64encode(p.read_bytes()).decode()
    logo_tag = '<img class="logo" alt="Councilor Enrique Pepen, District 5" src="data:image/png;base64,' + b64 + '">'

counts = v3.groupby("type")["reports"].sum().sort_values(ascending=False)
types = counts.index.tolist()
pick = alt.param(name="rtype", value=types[0],
                 bind=alt.binding_select(options=types, name="Problem type:  "))

dots = (alt.Chart(v3).transform_filter(alt.datum.type == pick)
        .mark_circle(opacity=.55, stroke="#fff", strokeWidth=.9)
        .encode(x=X, y=Y,
                size=alt.Size("reports:Q", title="Times reported",
                              scale=alt.Scale(type="sqrt", range=[55, 700]),
                              legend=alt.Legend(orient="right", direction="vertical", offset=22,
                                                symbolFillColor="#9AA0A6", symbolStrokeWidth=0,
                                                values=[5,10,20,40,80], labelFontSize=12,
                                                titleFontSize=11.5, titlePadding=6)),
                color=alt.Color("neighborhood:N", title="Neighborhood",
                                scale=alt.Scale(range=NB),
                                legend=alt.Legend(orient="right", direction="vertical", offset=22,
                                                  labelFontSize=12, titleFontSize=11.5, symbolSize=120)),
                order=alt.Order("reports:Q", sort="descending"),
                tooltip=[alt.Tooltip("type:N", title="Problem"),
                         alt.Tooltip("reports:Q", title="Times reported"),
                         alt.Tooltip("neighborhood:N", title="Neighborhood"),
                         alt.Tooltip("first_report:N", title="First reported"),
                         alt.Tooltip("last_report:N", title="Most recent"),
                         alt.Tooltip("years_apart:Q", title="Years between")]))

vmap = (alt.layer(outline, dots).properties(width=W, height=H)
        .resolve_scale(size="independent").add_params(pick))

a = (v1[v1["requests"] >= 100].dropna(subset=["median_open_age"])
     .sort_values("median_open_age", ascending=False).head(12))
bars = alt.Chart(a).mark_bar(color=RED, cornerRadiusEnd=2, height=18).encode(
    x=alt.X("median_open_age:Q", title="Days waiting", axis=alt.Axis(grid=True, tickCount=5)),
    y=alt.Y("type:N", sort="-x", title=None, axis=alt.Axis(labelLimit=320, labelPadding=8)),
    tooltip=[alt.Tooltip("type:N", title="Problem"),
             alt.Tooltip("median_open_age:Q", title="Days waiting", format=".0f"),
             alt.Tooltip("requests:Q", title="Total requests", format=",")])
lab = alt.Chart(a).mark_text(align="left", dx=6, color=MUT, fontSize=12).encode(
    x="median_open_age:Q", y=alt.Y("type:N", sort="-x"),
    text=alt.Text("median_open_age:Q", format=".0f"))
vage = (bars + lab).properties(width=520, height=alt.Step(30))

s = v2[v2["requests"] >= 100].copy()
s["grp"] = (s["type"] == "Sidewalk Repair (Make Safe)").map(
    {True: "Sidewalk repair", False: "Every other problem type"})
vq = (alt.Chart(s).mark_point(filled=True, opacity=.9, stroke="#fff", strokeWidth=1)
      .encode(x=alt.X("n_queues:Q", title="Separate work queues a request can pass through",
                      axis=alt.Axis(grid=True)),
              y=alt.Y("p90_days:Q", title="Days for the slowest 10% (log scale)",
                      scale=alt.Scale(type="log"), axis=alt.Axis(grid=True, tickCount=5)),
              color=alt.Color("grp:N", title=None,
                              scale=alt.Scale(domain=["Sidewalk repair","Every other problem type"],
                                              range=[RED, "#C9CCD1"]),
                              legend=alt.Legend(orient="top-left", direction="horizontal")),
              size=alt.Size("grp:N", scale=alt.Scale(
                            domain=["Sidewalk repair","Every other problem type"],
                            range=[420, 85]), legend=None),
              tooltip=[alt.Tooltip("type:N", title="Problem"),
                       alt.Tooltip("n_departments:Q", title="Departments"),
                       alt.Tooltip("n_queues:Q", title="Work queues"),
                       alt.Tooltip("median_days:Q", title="Typical days", format=".2f"),
                       alt.Tooltip("p90_days:Q", title="Slowest 10%, days", format=".0f")])
      .properties(width=560, height=380))


v5 = pd.read_csv(f"{D}/v5_top_by_neighborhood.csv")
v5["type"] = v5["type"].str.replace("_", " ", regex=False)
nb_order = (v5.groupby("neighborhood")["nb_total"].first()
            .sort_values(ascending=False).index.tolist())

v5bars = (alt.Chart(v5).mark_bar(color=RED, cornerRadiusEnd=2, height=20)
          .encode(x=alt.X("requests:Q", title="Requests, 2023-2025",
                          axis=alt.Axis(grid=True, tickCount=4)),
                  y=alt.Y("rank:O", title=None, axis=None),
                  tooltip=[alt.Tooltip("neighborhood:N", title="Neighborhood"),
                           alt.Tooltip("type:N", title="Problem"),
                           alt.Tooltip("requests:Q", title="Requests", format=","),
                           alt.Tooltip("pct:Q", title="Share of neighborhood", format=".1f")]))
v5text = (alt.Chart(v5).mark_text(align="left", dx=8, color="#3A3A3E", fontSize=12.5)
          .encode(x=alt.X("requests:Q"), y=alt.Y("rank:O", axis=None),
                  text=alt.Text("type:N")))
vtop = ((v5bars + v5text)
        .properties(width=330, height=alt.Step(26))
        .facet(row=alt.Row("neighborhood:N", title=None, sort=nb_order,
                           header=alt.Header(labelFontSize=14, labelFontWeight=600,
                                             labelColor=INK, labelAnchor="start",
                                             labelPadding=6)))
        .resolve_scale(x="independent"))

def J(c):
    return (c.configure_view(stroke=None)
             .configure(font=FONT, background="transparent")
             .configure_axis(domainColor="#E3E5E8", gridColor="#EFF1F3", tickColor="#E3E5E8",
                             labelColor=MUT, titleColor=MUT, labelFontSize=12.5,
                             titleFontSize=12.5, titleFontWeight="normal", titlePadding=12)
             .configure_legend(labelColor=MUT, titleColor=MUT, labelFontSize=12.5,
                               titleFontSize=12, titleFontWeight=500, symbolStrokeWidth=0)
             .to_json())

tbl = (v3.sort_values("reports", ascending=False).head(25)
       [["type","neighborhood","reports","first_report","last_report","years_apart"]]
       .rename(columns={"type":"Problem","neighborhood":"Neighborhood","reports":"Times reported",
                        "first_report":"First reported","last_report":"Most recent",
                        "years_apart":"Years between"}))

n_loc, n_rep = len(v3), int(v3["reports"].sum())
sw = v2[v2["type"] == "Sidewalk Repair (Make Safe)"].iloc[0]

CSS = """
 *{box-sizing:border-box}
 body{font-family:FONTSTACK;margin:0;padding:0 0 96px;color:INKC;background:#F7F5F3;
      line-height:1.6;-webkit-font-smoothing:antialiased}
 .wrap{max-width:1180px;margin:0 auto;padding:0 36px}
 .band{background:REDDC;padding:34px 0 30px;margin-bottom:46px}
 .band .wrap{display:flex;justify-content:space-between;align-items:flex-start;gap:36px}
 h1{font-family:'Source Serif 4',Georgia,serif;font-size:39px;line-height:1.12;margin:0 0 12px;
    font-weight:600;letter-spacing:-.015em;color:#fff}
 .sub{color:#E8C9CE;font-size:12.5px;margin:0;letter-spacing:.09em;font-weight:500}
 .logo{height:52px;flex:none;margin-top:6px;background:#fff;padding:9px 14px;border-radius:4px}
 .lead{font-family:'Source Serif 4',Georgia,serif;font-size:21px;line-height:1.55;margin:0;
       padding:30px 34px;background:#fff;border-left:4px solid REDC;border-radius:0 6px 6px 0;
       box-shadow:0 1px 3px rgba(0,0,0,.05)}
 h2{font-size:15.5px;font-weight:600;letter-spacing:.07em;text-transform:uppercase;color:REDC;
    margin:72px 0 10px;padding-top:20px;border-top:2px solid #E3DEDA}
 h2 .n{color:#C9A0A8;margin-right:10px}
 .take{font-size:19px;line-height:1.5;margin:0 0 22px;max-width:780px}
 h3{font-size:13px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:MUTC;
    margin:40px 0 0}
 .chart{margin:10px 0 0;padding:22px 14px 14px;background:#fff;border:1px solid #EAE7E4;
        border-radius:6px;box-shadow:0 1px 3px rgba(0,0,0,.05)}
 .nums{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:#EAE7E4;
       border:1px solid #EAE7E4;border-radius:6px;overflow:hidden;margin:26px 0 30px;
       box-shadow:0 1px 3px rgba(0,0,0,.05)}
 .num{background:#fff;padding:20px 22px;transition:background .15s}
 .num:hover{background:#FBF7F8}
 .num b{display:block;font-size:30px;font-weight:600;color:REDDC;letter-spacing:-.02em;line-height:1.1}
 .num span{font-size:12.5px;color:MUTC;display:block;margin-top:4px}
 table{border-collapse:collapse;font-size:13px;width:100%;margin-top:16px;background:#fff;
       border:1px solid #EAE7E4;border-radius:6px;overflow:hidden}
 th{background:#FAF8F6;font-weight:600;font-size:11.5px;letter-spacing:.05em;
    text-transform:uppercase;color:MUTC}
 th,td{border-bottom:1px solid #EFECE9;padding:9px 11px;text-align:left}
 tbody tr:hover{background:#FBF7F8}
 .note{margin-top:80px;padding:30px 32px;background:#fff;border-top:3px solid REDC;
       border-radius:0 0 6px 6px;box-shadow:0 1px 3px rgba(0,0,0,.05)}
 .note b.h{display:block;font-size:12.5px;letter-spacing:.06em;text-transform:uppercase;
           color:REDC;margin-bottom:14px}
 .note ul{margin:0;padding-left:18px}
 .note li{margin-bottom:11px;font-size:14px;color:#38383C}
"""
CSS = (CSS.replace("FONTSTACK", FONT).replace("REDDC", RED_D)
          .replace("REDC", RED).replace("INKC", INK).replace("MUTC", MUT))

HTML = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>District 5 &mdash; what happens after a 311 report</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Source+Serif+4:opsz,wght@8..60,600&display=swap" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/vega@5.25.0"></script>
<script src="https://cdn.jsdelivr.net/npm/vega-lite@5.16.3"></script>
<script src="https://cdn.jsdelivr.net/npm/vega-embed@6.22.2"></script>
<style>__CSS__</style></head><body>

<div class="band"><div class="wrap">
<div><h1>What happens after someone<br>reports a problem in District&nbsp;5</h1>
<p class="sub">BOSTON 311 SERVICE REQUESTS &middot; JANUARY 2023 &ndash; DECEMBER 2025 &middot; NORTHEASTERN UNIVERSITY DS 4200</p></div>
__LOGO__
</div></div>

<div class="wrap">

<p class="lead">Boston's 311 system records a request as either <b>open</b> or <b>closed</b>. There is
nothing in between. A case can be marked closed while the City is still working on it, or when it
moves to another department &mdash; and the record looks the same either way. So neither this office
nor the resident can tell what actually happened. This page shows what that costs.</p>

<h2><span class="n">01</span>The same problems keep coming back to the same places</h2>
<p class="take">Each circle is one place where the same problem was reported again after a previous
case was closed &mdash; __NREP__ repeat reports across __NLOC__ locations. The City's own records flag
only 1,827 of them as duplicates. Bigger circle, more times reported.</p>
<div class="chart" id="v1"></div>

<h3>Most-reported locations</h3>
__TABLE__

<h2><span class="n">02</span>How long requests have been waiting</h2>
<p class="take">Because "closed" doesn't reliably mean fixed, time elapsed is the more honest
measure. This is how long the still-open requests in District 5 have been sitting.</p>
<div class="chart" id="v2"></div>

<h2><span class="n">03</span>Sidewalks: why a request stalls</h2>
<p class="take">You described sidewalks lifted by tree roots, where Parks has to inspect the tree
before Public Works can repair the pavement. Sidewalk repair crosses more departments than almost
any other request type, and it has one of the longest tails in the data.</p>
<div class="nums">
<div class="num"><b>__SWMED__ days</b><span>typical request</span></div>
<div class="num"><b>__SWP90__ days</b><span>the slowest 10%</span></div>
<div class="num"><b>__SWDEP__</b><span>City departments</span></div>
<div class="num"><b>__SWQ__</b><span>separate work queues</span></div>
</div>
<div class="chart" id="v3"></div>

<h2><span class="n">04</span>What gets reported most, by neighborhood</h2>
<p class="take">Requested by the office. The top five look much the same across the district &mdash;
trash, bulk-item pickup and street cleaning lead everywhere. The differences are in the order and in
what sits just below.</p>
<div class="chart" id="v4"></div>

<h2><span class="n">05</span>How this page changed</h2>
<p class="take">Built across two calls with the District 5 office, in December 2026. Everything below
changed because of something the office told us.</p>
<div class="chart" style="padding:26px 30px;">
<table style="margin-top:0;">
<tr><th>What the office said</th><th>What we changed</th></tr>
<tr><td>&ldquo;Closed&rdquo; doesn&rsquo;t mean fixed</td><td>Dropped open/closed rates entirely</td></tr>
<tr><td>There is no working status in 311</td><td>Showed days waiting instead of status</td></tr>
<tr><td>We have no way to see repeat reports</td><td>Built the map in section 01</td></tr>
<tr><td>&ldquo;Where did the 87 reports come from?&rdquo;</td><td>Added the most-reported locations table</td></tr>
<tr><td>Sidewalks are the core issue</td><td>Gave sidewalks their own section</td></tr>
<tr><td>&ldquo;Could you add a top five per neighborhood?&rdquo;</td><td>Section 04, built the same day</td></tr>
<tr><td>Our own check: 2026 volumes collapsed</td><td>Cut to three complete years</td></tr>
</table>
</div>

<div class="note"><b class="h">How to read this, and what it can't tell you</b>
<ul>
<li><b>"Closed" does not mean fixed.</b> It means the request is no longer open in the system. A case
can close while work continues, or when it moves to another department, and the record does not
distinguish. Your office told us this directly.</li>
<li><b>January 2023 &ndash; December 2025</b>, from the City's public records on Analyze Boston. We
excluded 2026 because request types moved to a new City system partway through the year &mdash;
street light requests go from 2,911 in 2025 to zero in 2026 &mdash; which would make whole categories
look like they vanished.</li>
<li><b>Locations are grouped by map coordinate</b>, accurate to roughly 35 feet. Some clusters are
busy intersections or large buildings where repeat reports are expected rather than a sign that
nothing was done.</li>
<li><b>About 6% of locations sit just outside the district outline.</b> These are cases the City
assigned to District 5 in its own records whose map coordinates fall slightly past the boundary,
mostly along the Roslindale edge. We kept the City's assignment rather than second-guessing it.</li>
<li><b>West Roxbury's share of District 5 is small</b> &mdash; 286 requests over three years, against
30,084 in Hyde Park. Its ranking is included for completeness but is not comparable to the others.</li>
<li><b>Parking enforcement, snow plowing and unshoveled sidewalks are excluded</b> &mdash; the first
isn't a repair, and the other two track snowfall more than City response.</li>
</ul></div>
</div>

<script>
vegaEmbed('#v1', __V1__, {actions:false});
vegaEmbed('#v2', __V2__, {actions:false});
vegaEmbed('#v3', __V3__, {actions:false});
vegaEmbed('#v4', __V4__, {actions:false});
</script></body></html>"""

HTML = (HTML.replace("__CSS__", CSS).replace("__LOGO__", logo_tag)
            .replace("__NREP__", f"{n_rep:,}").replace("__NLOC__", f"{n_loc:,}")
            .replace("__TABLE__", tbl.to_html(index=False, border=0))
            .replace("__SWMED__", f"{sw.median_days:.1f}").replace("__SWP90__", f"{sw.p90_days:.0f}")
            .replace("__SWDEP__", str(int(sw.n_departments))).replace("__SWQ__", str(int(sw.n_queues)))
            .replace("__V4__", J(vtop)).replace("__V1__", J(vmap)).replace("__V2__", J(vage)).replace("__V3__", J(vq)))

pathlib.Path(OUT).write_text(HTML, encoding="utf-8")
print(f"wrote {OUT}  ({len(HTML)/1024:.0f} KB)  map {W}x{H}")
