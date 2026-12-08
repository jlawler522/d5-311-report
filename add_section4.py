import pandas as pd, pathlib

df = pd.read_csv("out/all_cases_clean.csv", low_memory=False)
df = df[(df.district == 5) & (df.year.between(2023, 2025))]
df = df[~df.type.isin(["Parking Enforcement", "Request for Snow Plowing",
                       "Unshoveled Sidewalk"])]

rows = []
for n, g in df.groupby("neighborhood"):
    if len(g) < 200:
        continue
    for rank, (t, c) in enumerate(g.type.value_counts().head(5).items(), start=1):
        rows.append({"neighborhood": n, "rank": rank, "type": t,
                     "requests": int(c), "pct": round(c / len(g) * 100, 1),
                     "nb_total": len(g)})
top = pd.DataFrame(rows)
top.to_csv("out_d5/v5_top_by_neighborhood.csv", index=False)
print(top.to_string(index=False))

p = pathlib.Path("build_page.py")
src = p.read_text(encoding="utf-8")

CHART = """
v5 = pd.read_csv(f"{D}/v5_top_by_neighborhood.csv")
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

"""
assert "def J(c):" in src, "anchor 1 missing"
src = src.replace("def J(c):", CHART + "def J(c):", 1)

SECTION = """<h2><span class="n">04</span>What gets reported most, by neighborhood</h2>
<p class="take">Requested by the office. The top five look much the same across the district &mdash;
trash, bulk-item pickup and street cleaning lead everywhere. The differences are in the order and in
what sits just below.</p>
<div class="chart" id="v4"></div>

"""
anchor = '<div class="note"><b class="h">How to read this'
assert anchor in src, "anchor 2 missing"
src = src.replace(anchor, SECTION + anchor, 1)

assert '.replace("__V1__", J(vmap))' in src, "anchor 3 missing"
src = src.replace('.replace("__V1__", J(vmap))',
                  '.replace("__V4__", J(vtop)).replace("__V1__", J(vmap))', 1)

a4 = "vegaEmbed(\'#v3\', __V3__, {actions:false});"
assert a4 in src, "anchor 4 missing"
src = src.replace(a4, a4 + "\nvegaEmbed(\'#v4\', __V4__, {actions:false});", 1)

p.write_text(src, encoding="utf-8")
print("\npatched build_page.py")
