import json
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

import engine as core
from demo import seed, DIR, NAMES
from reports import report

st.set_page_config(page_title="ForensicLens", page_icon="🔍", layout="wide")
st.markdown("""<style>
.block-container{padding-top:3.6rem;max-width:1420px}
[data-testid=stMetric]{background:linear-gradient(120deg,#12243a,#101b2c);border:1px solid #233951;
padding:16px 20px;border-radius:14px}
[data-testid=stMetricValue]{font-family:monospace;color:#77ead3}
h1,h2,h3{letter-spacing:-.035em}
[data-testid=stSidebar] h2{color:#78ebd6}
[data-testid=stSidebar] [role=radiogroup] label{padding:.46rem .8rem;border-radius:9px;width:100%}
[data-testid=stSidebar] [role=radiogroup] label:has(input:checked){background:#193b45;color:#83f5dd}
</style>""",unsafe_allow_html=True)

local = os.getenv("FORENSICLENS_MODE") == "local"
ss = st.session_state
if "db" not in ss or ss.local != local:
    if local:
        folder = Path(os.getenv("FORENSICLENS_HOME",Path.home()/".forensiclens"))
        folder.mkdir(mode=0o700,parents=True,exist_ok=True)
        db = core.connect(folder/"cases.sqlite")
    else:
        db = core.connect()
        with st.spinner("Indexing fictional evidence…"):
            seed(db)
    ss.db, ss.local = db, local
db = ss.db
cases = {r["id"]:dict(r) for r in db.execute("SELECT * FROM cases ORDER BY created DESC")}
pages = ["Overview","Case Management","Evidence Upload","Metadata Analysis",
         "Hash Verification","Timeline","Reports"]
with st.sidebar:
    st.header("◈  ForensicLens")
    st.caption("DIGITAL INVESTIGATIONS    /    01")
    st.divider()
    if cases:
        if "pending" in ss:
            ss.active = ss.pop("pending")
        cid = st.selectbox("Active case",list(cases),key="active")
    page = st.radio("Workspace",pages,label_visibility="collapsed")
    st.divider()
    st.badge("Local • authorized testing" if local else "Training • fictional data",color="green")
    st.caption("SQLite   /   SHA-256 + SHA-512")
if not cases:
    page = pages[1]
st.caption("FORENSICLENS    /    " + ("LOCAL WORKSPACE" if local else "TRAINING WORKSPACE"))
st.title(page)
if page == pages[1]:
    if local:
        with st.form("new",clear_on_submit=True):
            desc = st.text_area("New case description",max_chars=500)
            if st.form_submit_button("Create case",type="primary"):
                try:
                    ss.pending = core.create(db,desc)
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
    else:
        st.info("Case creation is available in local mode. The training case resets on refresh.")
    st.subheader("Case register")
    if cases:
        st.dataframe(list(cases.values()),hide_index=True)
    else:
        st.stop()

case = cases[cid]
items = core.rows(db,"evidence",cid)
events = core.rows(db,"events",cid)
st.text(case["description"])
if not core.intact(events):
    st.error("Activity log link check failed. Review the underlying records.")


def inventory():
    st.subheader("Evidence inventory")
    if items:
        st.dataframe([{k:i[k] for k in ("id","name","kind","size","observed","duplicate")} for i in items],
                     hide_index=True,column_config={"size":"Bytes","duplicate":"Matches ID","observed":"Ingested UTC"})
    else:
        st.info("Add the first file in Evidence Upload.")


if page == pages[0]:
    cols = st.columns(4)
    for col,label,value in zip(cols,["Evidence files","Unique digests","Duplicate copies","Checks recorded"],
                               [len(items),len({i["sha256"] for i in items}),sum(bool(i["duplicate"]) for i in items),
                                sum("match" in e["action"] for e in events)]):
        col.metric(label,value)
    if items:
        a,b = st.columns([4,5])
        with a.container(border=True):
            st.subheader("File composition")
            fig = px.pie(pd.DataFrame(items)[["kind"]],names="kind",hole=.69,
                         color_discrete_sequence=["#62e1c2","#7c99ff","#fdbd70","#cb98fa"])
            fig.update_layout(height=253,margin=dict(t=10,b=10,l=10,r=10))
            st.plotly_chart(fig)
        with b.container(border=True):
            st.subheader("Recent activity")
            for e in events[-5:][::-1]:
                st.caption(e["observed"][11:19]+" UTC    /    "+e["eid"])
                st.write(e["action"])
    inventory()
    if not local:
        with st.expander("Training answer key"):
            st.write("The JPEGs match. revision.txt differs from note.txt. ReportLab uses a fixed PDF date for reproducibility.")
            st.json((DIR/"expected.json").read_text(),expanded=False)
elif page == pages[1]:
    inventory()
elif page == pages[2]:
    if local:
        st.caption("Authorized files only • 5 MiB each • single-frame images up to 12 MP • unencrypted PDF up to 500 pages")
        with st.form("upload"+cid,clear_on_submit=True):
            upload = st.file_uploader("Evidence",type=["jpg","jpeg","png","pdf","txt"])
            if st.form_submit_button("Ingest evidence",type="primary") and upload:
                try:
                    eid = core.ingest(db,cid,upload.name,upload.getvalue())
                    items = core.rows(db,"evidence",cid)
                    st.success("Recorded "+eid)
                    if items[-1]["duplicate"]:
                        st.warning("Matches "+items[-1]["duplicate"])
                except ValueError as exc:
                    st.error(str(exc))
    else:
        st.info("Public uploads are disabled. Only bundled fictional files are indexed.")
    inventory()
elif not items:
    inventory()
elif page in pages[3:5]:
    choices = {i["id"]:i for i in items}
    eid = st.selectbox("Evidence record",list(choices),format_func=lambda k:choices[k]["name"]+"   /   "+k)
    item = choices[eid]
    st.caption(f"{item['kind']}   •   {item['size']:,} bytes   •   Observed {item['observed']}")
    if item["duplicate"]:
        st.info("Both hashes match "+item["duplicate"])
    if page == pages[3]:
        st.subheader("Extracted properties")
        st.dataframe([{"Property":k,"Value":str(v)} for k,v in json.loads(item["metadata"]).items()],hide_index=True)
        st.caption("Embedded values are untrusted. Absent fields may be missing or unsupported.")
    else:
        st.subheader("Ingestion digests")
        for key in ("sha256","sha512"):
            st.caption(key.upper())
            st.code(item[key],wrap_lines=True)
        candidate = None
        if local:
            f = st.file_uploader("Optional comparison file",type=["jpg","jpeg","pdf","png","txt"],key=eid)
            if f:
                candidate = (f.name,f.getvalue())
        else:
            name = st.selectbox("Compare against",["Stored original",*NAMES])
            if name in NAMES:
                candidate = (name,(DIR/name).read_bytes())
        if st.button("Verify both hashes",type="primary"):
            try:
                match,pair = core.verify(db,cid,eid,candidate)
                (st.success if match else st.error)("Both digests match" if match else "Digest mismatch")
                st.code("\n".join(pair),wrap_lines=True)
            except ValueError as exc:
                st.error(str(exc))
        st.caption("Only the outcome and selected evidence ID enter the activity log.")
elif page == pages[5]:
    st.caption(core.NOTICE)
    data = pd.DataFrame(core.timeline(items,events))
    for source in data.source.unique():
        subset = data[data.source==source].copy()
        with st.expander(source,expanded=True):
            subset["time"] = pd.to_datetime(subset.time,format="ISO8601")
            fig = px.scatter(subset,x="time",y="event",hover_data=["id"],color_discrete_sequence=[
                "#fdbd70" if source.startswith("Embedded") else "#62e1c2"])
            fig.update_traces(marker_size=13)
            fig.update_layout(height=260,margin=dict(t=15,b=10),xaxis_title=None,yaxis_title=None)
            st.plotly_chart(fig,key=source)
            st.dataframe(subset,hide_index=True)
    with st.expander("Hash-linked audit records"):
        st.write("Links consistent" if core.intact(events) else "Link failure")
        st.dataframe(events,hide_index=True)
else:
    st.caption(core.NOTICE)
    for col,full in zip(st.columns(2),[False,True]):
        with col.container(border=True):
            title = "Investigation" if full else "Inventory"
            st.subheader(title+" PDF")
            st.write("Inventory, extracted metadata and activity links" if full else "File details, digests and verification findings")
            st.download_button("Download "+title.lower(),report(case,items,events,full),
                               cid+"-"+title+".pdf","application/pdf",type="primary")
    st.warning("Reports may contain sensitive filenames and metadata. Store them securely.")

