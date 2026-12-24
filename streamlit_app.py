"""Sightline - employer-source analytics job search. Private profile stays in session."""
import csv
import io
import re
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime
from urllib.parse import urlsplit
import streamlit as st
from catalog import EMPLOYERS
from discovery import Job, scan_all, in_window, CT, official_date, closed, stamp
from matching import Profile, SKILLS, DOMAINS, extract_skills, match_job

st.set_page_config(page_title="Sightline | Career search", page_icon="🔎", layout="wide", initial_sidebar_state="expanded")
st.markdown("""
<style>
.stApp { background: #f6f8fb; }
[data-testid="stSidebar"] { background: #eef2f7; }
[data-testid="stMetric"] { background: white; padding: 14px 18px; border: 1px solid #dde4ed; border-radius: 12px; }
h1,h2,h3 { letter-spacing: -.035em; }
[data-testid="stExpander"] { background: white; border-radius: 10px; }
[data-testid="stMarkdownContainer"] p { line-height: 1.5; }
</style>
""", unsafe_allow_html=True)

SECTORS=sorted(set(e.sector for e in EMPLOYERS))
LOCATIONS=["Austin metro","San Antonio","US remote","Remote — verify states","Other Texas"]
TIERS=["High priority","Reasonable","Manual review","Stretch","Excluded"]
STATUS=["Saved","Applied","Interviewing","Rejected","Not interested"]
WINDOWS=["Today","Last 5h","Last 24h","Last 48h","Last 72h","Last 7d","All active","Unverified date"]
DEFAULT=Profile()
for k,v in {"jobs":[], "reports":[], "scan_time":"", "tracker":{}, "manual":[], "skills":sorted(DEFAULT.skills),"domain_choices":sorted(DEFAULT.domains)}.items():
    if k not in st.session_state: st.session_state[k]=v

@st.cache_data(ttl=1800, max_entries=12, show_spinner=False)
def public_scan(scope, sectors):
    # Only public job information enters the shared cache; never profile/resume data.
    entries=tuple(e for e in EMPLOYERS if e.sector in sectors and (scope=="All configured employers" or e.local))
    return scan_all(entries), stamp()

def read_resume(file):
    if file.size>3_000_000: raise ValueError("Maximum file size is 3 MB.")
    if file.name.lower().endswith(".txt"):
        return file.getvalue().decode("utf-8",errors="replace")
    with zipfile.ZipFile(io.BytesIO(file.getvalue())) as z:
        info=z.getinfo("word/document.xml")
        if info.file_size>4_000_000: raise ValueError("Document text too large.")
        root=ET.fromstring(z.read(info))
        return "\n".join("".join(p.itertext()) for p in root.iter() if p.tag.endswith("}p"))

def csv_bytes(rows,fields):
    output=io.StringIO()
    w=csv.DictWriter(output,fieldnames=fields,extrasaction="ignore")
    w.writeheader()
    for row in rows:
        # Prevent spreadsheet formula interpretation.
        w.writerow({k:("'"+v if isinstance(v,str) and v.startswith(("=","+","-","@","\t","\r")) else v) for k,v in row.items()})
    return output.getvalue().encode("utf-8-sig")

def safe_url(url):
    try: return urlsplit(url).scheme=="https" and bool(urlsplit(url).hostname)
    except ValueError: return False

with st.sidebar:
    st.title("Sightline")
    st.caption("Employer-source career search")
    nav=st.radio("Workspace",["Jobs","Profile & resumes","Employer coverage","Manual review","Application tracker"],label_visibility="collapsed")
    st.divider()
    st.subheader("Scan employers")
    scope=st.radio("Scope",["Austin / Texas priority","All configured employers"])
    selected=st.multiselect("Industries",SECTORS,default=SECTORS)
    configured=[e for e in EMPLOYERS if e.sector in selected and (scope=="All configured employers" or e.local)]
    st.caption(f"{len(configured)} configured sources · {sum(e.adapter!='manual' for e in configured)} automated attempts")
    if st.button("Scan employer sites",type="primary",use_container_width=True,disabled=not configured):
        with st.spinner("Reading employer sites. A larger scan may take a few minutes."):
            (jobs,reports),scanned=public_scan(scope,tuple(sorted(selected)))
            st.session_state.jobs=jobs
            st.session_state.reports=reports
            st.session_state.scan_time=scanned
    st.caption("Public sources cached for 30 minutes to reduce load. No AI key required.")
    st.divider()
    years=st.number_input("Professional experience (years)",min_value=0.0,max_value=50.0,value=2.5,step=.5)
    degree=st.selectbox("Highest degree",["None","Associate","Bachelor's","Master's","Doctorate"],index=2)
    with st.expander("Eligibility"):
        citizen=st.checkbox("US citizen")
        clearance=st.checkbox("Active security clearance")
        lic=st.checkbox("Relevant professional license (verify type)")
        st.caption("US remote does not guarantee Texas eligibility. Review any visa, state or export-control restriction on the employer posting.")
    st.caption("Profile defaults are editable examples, not verified credentials.")

profile=Profile(years,set(st.session_state.skills),set(st.session_state.domain_choices),degree,citizen,clearance,lic)
reports=st.session_state.reports
jobs=st.session_state.jobs
if nav=="Profile & resumes":
    st.title("Your matching profile")
    st.write("Select only skills and industries you can substantiate. Uploading a resume suggests skills; you must confirm them. No resume is sent to an external AI.")
    resume=st.file_uploader("Add a resume (.docx or .txt)",type=["docx","txt"])
    if resume:
        try:
            suggestions=sorted(extract_skills(read_resume(resume)))
            st.write("Detected skill mentions:",", ".join(suggestions) or "No recognized skills")
            if st.button("Add detected skills to profile"):
                st.session_state.skills=sorted(set(st.session_state.skills)|set(suggestions))
                st.rerun()
        except Exception as e: st.error(f"Could not read resume: {e}")
    st.multiselect("Skills you can demonstrate",list(SKILLS),key="skills")
    st.multiselect("Professional domain experience",list(DOMAINS),key="domain_choices")
    st.caption("Experience and degree are editable in the sidebar. Data is session-only; refreshing or closing the browser may reset it. PDF resumes and permanent multi-resume storage are not implemented yet.")
elif nav=="Employer coverage":
    st.title("Employer coverage")
    st.write("A directory entry is not a successfully scanned employer. Restricted and unsupported portals remain visible.")
    last={r["Employer"]:r for r in reports}
    filter_sector=st.selectbox("Industry",["All"]+SECTORS)
    rows=[]
    for e in EMPLOYERS:
        if filter_sector!="All" and e.sector!=filter_sector: continue
        rows.append(last.get(e.name,{"Employer":e.name,"Sector":e.sector,"Adapter":e.adapter,"Portal":e.portal,"Status":"Manual portal" if e.adapter=="manual" else "Not scanned","Found":0,"Examined":0,"Note":"Open employer career page" if e.adapter=="manual" else "Runtime check pending","Checked":""}))
    st.dataframe(rows,use_container_width=True,hide_index=True,column_config={"Portal":st.column_config.LinkColumn("Employer career page")})
    st.download_button("Download coverage report",csv_bytes(rows,["Employer","Sector","Adapter","Portal","Status","Found","Examined","Note","Checked"]),"sightline-coverage.csv","text/csv")
    st.info("No successful read does not mean zero openings. GovernmentJobs/CAPPS and other manual sources are not automatically queried. Workday and HTML integrations are limited searches and may be blocked by the employer. The directory is a curated seed catalog, not all Austin companies.")
elif nav=="Manual review":
    st.title("Review a posting")
    st.write("For employers that cannot be automatically read, paste the full official job description to check fit. These results do not enter verified search results.")
    with st.form("review"):
        employer=st.text_input("Employer")
        title=st.text_input("Job title")
        url=st.text_input("Official posting URL (HTTPS)")
        location=st.text_input("Job location or remote states")
        employment=st.selectbox("Employment",["Not stated","Full-time","W2 contract","Contract-to-hire","Part-time","1099"])
        posted=st.text_input("Employer posting date (optional, YYYY-MM-DD)")
        description=st.text_area("Full job description",height=220,max_chars=40000)
        add=st.form_submit_button("Evaluate posting")
    if add:
        if not title or not employer or not description or not safe_url(url):
            st.error("Employer, title, HTTPS posting link and description are required.")
        else:
            j=Job(employer,"Manual",title,location,employment,description,url,"Manual",url,official_date(posted),"User supplied, not verified",checked=stamp())
            st.session_state.manual=[x for x in st.session_state.manual if x.url!=url]+[j]
    for j in reversed(st.session_state.manual):
        result=match_job(j,profile)
        with st.expander(j.title+" · "+result["tier"],expanded=True):
            st.write(j.employer+" | "+j.location)
            st.link_button("Open supplied posting",j.url)
            st.write("Experience:",str(result["minimum"]) if result["minimum"] is not None else "Not stated")
            for line in result["hard"]+result["gaps"]: st.warning(line)
            st.write("Matching skill mentions:",", ".join(result["skills"]) or "None")
            for line in result["evidence"]: st.write("• "+line)
elif nav=="Application tracker":
    st.title("Application tracker")
    records=list(st.session_state.tracker.values())
    if not records: st.info("Save or mark an application from a job's details.")
    else:
        for key,entry in list(st.session_state.tracker.items()):
            with st.container(border=True):
                st.subheader(entry["title"])
                st.write(entry["employer"])
                status=st.selectbox("Status",STATUS,index=STATUS.index(entry["status"]),key="tr"+key)
                entry["status"]=status
                if safe_url(entry["url"]): st.link_button("Employer posting",entry["url"])
                if st.button("Remove",key="remove"+key):
                    del st.session_state.tracker[key]; st.rerun()
        st.download_button("Export tracker",csv_bytes(records,["employer","title","url","status","saved_at"]),"sightline-tracker.csv","text/csv")
    st.caption("Session-only tracker. Export to preserve it; persistent accounts are a later feature.")
else:
    st.title("Find your next opportunity")
    st.caption("Austin metro first · San Antonio · US remote · Employer career sites only")
    successful=sum(r["Status"] in {"Read OK","Partial"} for r in reports)
    counts=st.columns(4)
    counts[0].metric("Employer directory",len(EMPLOYERS))
    counts[1].metric("Sources read",successful)
    counts[2].metric("Unavailable / errors",sum(r["Status"] in {"Source error","Blocked / throttled","Restricted"} for r in reports))
    counts[3].metric("Candidate postings",len(jobs))
    if st.session_state.scan_time:
        try: st.caption("Last result: "+datetime.fromisoformat(st.session_state.scan_time).astimezone(CT).strftime("%b %d, %Y %I:%M %p CT"))
        except ValueError: pass
    else:
        st.info("Start with **Scan employer sites** in the sidebar. No sample or fabricated job listings are shown.")
    col1,col2,col3=st.columns([2,2,2])
    search=col1.text_input("Search",placeholder="Employer, job title, SQL…")
    window=col2.selectbox("Posting date",WINDOWS,index=4)
    chosen_tiers=col3.multiselect("Qualification",TIERS,default=TIERS[:3])
    locations=st.multiselect("Job location",LOCATIONS,default=LOCATIONS[:4])
    sectors=st.multiselect("Show industries",SECTORS,default=SECTORS)
    include_reposts=st.checkbox("Include employer last-published / possible repost dates",value=True)
    hide_tracked=st.checkbox("Hide applied, rejected and dismissed",value=True)
    st.caption("Date-only entries never receive an invented time. Exact hourly filters are conservative; unknown dates remain separate. US remote is potentially eligible, not verified Texas eligibility.")
    matched=[]
    all_matches=[(j,match_job(j,profile)) for j in jobs if not closed(j)]
    for j,r in all_matches:
        if r["tier"] not in chosen_tiers or r["location"] not in locations or j.sector not in sectors: continue
        if search and not all(word.lower() in (j.employer+" "+j.title+" "+j.description).lower() for word in search.split()): continue
        if not include_reposts and "last published" in j.date_kind: continue
        if not in_window(j,window): continue
        if hide_tracked and st.session_state.tracker.get(j.url,{}).get("status") in {"Applied","Rejected","Not interested"}: continue
        matched.append((j,r))
    # Fit takes precedence over location; then date newest-first.
    matched.sort(key=lambda x:x[0].posted,reverse=True)
    matched.sort(key=lambda x:(TIERS.index(x[1]["tier"]),LOCATIONS.index(x[1]["location"])))
    st.subheader(f"{len(matched)} results")
    if reports:
        with st.expander("Filter diagnostics"):
            st.write("Scanned candidate postings:",len(jobs))
            st.write("All qualification categories:",{t:sum(r["tier"]==t for _,r in all_matches) for t in TIERS})
            st.write("Missing verified date:",sum(not j.posted for j,_ in all_matches))
            st.write("Matching selected date window:",sum(in_window(j,window) for j,_ in all_matches))
            st.write("After all current filters:",len(matched))
            if successful<len(reports): st.warning("Some sources were manual, restricted or failed. See Employer coverage.")
    if not matched and reports:
        st.info("No results meet these selected filters among the sources actually read. Try All active, Unverified date or Manual review; this is not evidence that no other vacancies exist.")
    per_page=20
    batch=st.number_input("Page",min_value=1,max_value=max(1,(len(matched)+per_page-1)//per_page),value=1,step=1)
    for j,r in matched[(batch-1)*per_page:batch*per_page]:
        with st.container(border=True):
            a,b=st.columns([4,1])
            a.markdown("#### "+j.title)
            a.caption(j.employer+" · "+j.sector)
            b.write(r["tier"])
            st.write(j.location+"  |  "+j.employment+"  |  "+(j.salary or "Compensation not supplied"))
            st.caption((j.posted or "Posting date unavailable")+" · "+j.date_kind+" · "+j.source+" · Listed on source at scan")
            if j.updated and not j.posted: st.caption("Employer updated: "+j.updated+" (not posting date)")
            if j.closing: st.caption("Employer closing date: "+j.closing)
            st.write("Experience: "+(f"{r['minimum']:g} years stated" if r["minimum"] is not None else "Not explicit")+" | Skills mentioned: "+(", ".join(r["skills"]) or "None"))
            c1,c2=st.columns([1,2])
            if safe_url(j.url): c1.link_button("Open employer posting / apply",j.url,use_container_width=True)
            current=st.session_state.tracker.get(j.url,{}).get("status")
            chosen=c2.selectbox("Track application",["Not tracked"]+STATUS,index=([ "Not tracked"]+STATUS).index(current or "Not tracked"),key="status"+j.url,label_visibility="collapsed")
            if chosen!="Not tracked":
                st.session_state.tracker[j.url]={"employer":j.employer,"title":j.title,"url":j.url,"status":chosen,"saved_at":stamp()}
            elif current: st.session_state.tracker.pop(j.url,None)
            with st.expander("Qualifications & evidence"):
                for line in r["hard"]+r["gaps"]: st.warning(line)
                if not r["hard"] and not r["gaps"]: st.success("No gaps detected by current rules. Read all mandatory requirements before applying.")
                for line in r["evidence"]: st.write("• "+line)
                if r["required"]:
                    st.markdown("**Extracted requirement passages**")
                    for line in r["required"][:20]: st.text(line[:420])
                if r["preferred"]:
                    st.markdown("**Preferred passages**")
                    for line in r["preferred"][:8]: st.text(line[:420])
                st.caption("Rule-based assessment only, not an ATS score or guarantee. Employer listing must still be open when you apply.")
    if matched:
        export=[{"Employer":j.employer,"Title":j.title,"Location":j.location,"Tier":r["tier"],"Posted":j.posted,"Date evidence":j.date_kind,"URL":j.url} for j,r in matched]
        st.download_button("Download current results",csv_bytes(export,["Employer","Title","Location","Tier","Posted","Date evidence","URL"]),"sightline-jobs.csv","text/csv")
