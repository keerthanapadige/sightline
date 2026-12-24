"""Read-only employer-source discovery. No aggregator feeds or generated job records."""
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, date, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit, urlencode
from urllib.robotparser import RobotFileParser
from html.parser import HTMLParser
from html import unescape
from zoneinfo import ZoneInfo
import json
import re
import time
from matching import ROLE, location_bucket

CT = ZoneInfo("America/Chicago")
UA = "SightlineJobs/0.1 (read-only career search)"
QUERY_TERMS = ("analyst","analytics","reporting","business intelligence","data engineer","data quality","performance specialist")
MAX_DETAIL = 24
MAX_BYTES = 12 * 1024 * 1024

@dataclass
class Job:
    employer: str
    sector: str
    title: str
    location: str
    employment: str
    description: str
    url: str
    source: str
    job_id: str
    posted: str = ""
    date_kind: str = "Unknown"
    updated: str = ""
    arrangement: str = ""
    salary: str = ""
    checked: str = ""
    closing: str = ""

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.chunks=[]; self.links=[]; self.ld=[]; self.script=False; self.script_data=[]; self.in_ld=False; self.skip=0; self.anchor=None
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="script":
            self.script=True
            self.in_ld=a.get("type","").lower()=="application/ld+json"
            self.script_data=[]
        elif tag in ("style","noscript"):
            self.skip+=1
        elif tag=="a" and a.get("href"):
            self.anchor=[a["href"],""]
        if tag in ("p","br","li","div","section","h1","h2","h3","h4","tr","dt","dd"):
            self.chunks.append("\n")
    def handle_endtag(self,tag):
        if tag=="script":
            if self.in_ld:
                try:
                    self.ld.append(json.loads("".join(self.script_data)))
                except (ValueError,TypeError):
                    pass
            self.script=False; self.in_ld=False
        elif tag in ("style","noscript"):
            self.skip=max(0,self.skip-1)
        elif tag=="a" and self.anchor is not None:
            self.links.append(tuple(self.anchor)); self.anchor=None
        elif tag in ("p","li","div","section","h1","h2","h3","h4","tr","dt","dd"):
            self.chunks.append("\n")
    def handle_data(self,data):
        if self.script:
            if self.in_ld: self.script_data.append(data)
            return
        if self.skip: return
        self.chunks.append(data)
        if self.anchor is not None: self.anchor[1]+=data
    @property
    def text(self):
        return "\n".join(" ".join(x.split()) for x in "".join(self.chunks).splitlines() if x.strip())

def page(raw):
    p=Page(); p.feed(raw or ""); return p

def plain(s):
    return page(unescape(s or "")).text

def list_text(items):
    if not items: return ""
    return "; ".join(str(x) for x in items if x)

def stamp():
    return datetime.now(timezone.utc).isoformat()

def official_date(value):
    if not value: return ""
    s=str(value).strip()
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}",s):
            return date.fromisoformat(s).isoformat()
        dt=datetime.fromisoformat(s.replace("Z","+00:00"))
        return dt.isoformat() if dt.tzinfo else dt.date().isoformat()
    except ValueError:
        pass
    for fmt in ("%b %d, %Y","%B %d, %Y","%m/%d/%Y","%m/%d/%y"):
        try: return datetime.strptime(s,fmt).date().isoformat()
        except ValueError: continue
    return ""

def relative_day(value, today=None):
    today=today or datetime.now(CT).date()
    t=str(value or "").strip().lower()
    if t=="posted today": return today.isoformat()
    if t=="posted yesterday": return (today-timedelta(days=1)).isoformat()
    m=re.fullmatch(r"posted (\d+) days? ago",t)
    return (today-timedelta(days=int(m.group(1)))).isoformat() if m else ""

def in_window(job, window, now=None):
    now=now or datetime.now(CT)
    if window=="All active": return True
    if not job.posted: return window=="Unverified date"
    if window=="Unverified date": return False
    try:
        if len(job.posted)==10:
            days=(now.astimezone(CT).date()-date.fromisoformat(job.posted)).days
            # A date-only result cannot prove an exact elapsed hour; include only
            # calendar days guaranteed to fit the selected full-day window.
            return 0<=days<{"Today":1,"Last 24h":1,"Last 48h":2,"Last 72h":3,"Last 7d":7}[window] if window!="Last 5h" else False
        dt=datetime.fromisoformat(job.posted.replace("Z","+00:00")).astimezone(CT)
        if window=="Today": return dt.date()==now.astimezone(CT).date() and dt<=now
        return timedelta(0)<=now-dt<=timedelta(hours={"Last 5h":5,"Last 24h":24,"Last 48h":48,"Last 72h":72,"Last 7d":168}[window])
    except (ValueError,KeyError): return False

def closed(job, now=None):
    now=now or datetime.now(CT)
    if not job.closing: return False
    try:
        if len(job.closing)==10: return date.fromisoformat(job.closing)<now.date()
        return datetime.fromisoformat(job.closing.replace("Z","+00:00")).astimezone(CT)<now
    except ValueError: return False

class SameHost(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if urlsplit(newurl).scheme!="https" or urlsplit(newurl).hostname!=urlsplit(req.full_url).hostname:
            raise ValueError("Redirect to a different host; verify employer portal manually")
        return super().redirect_request(req,fp,code,msg,headers,newurl)

class Client:
    def __init__(self):
        self.opener=build_opener(SameHost())
        self.last=0.
        self.robots={}
    def raw(self,url,data=None):
        if urlsplit(url).scheme!="https": raise ValueError("Only HTTPS employer sources")
        wait=.55-(time.monotonic()-self.last)
        if wait>0: time.sleep(wait)
        headers={"User-Agent":UA,"Accept":"application/json, text/html, application/xml;q=0.9, */*;q=0.5"}
        if data is not None: headers["Content-Type"]="application/json"
        request=Request(url,data=json.dumps(data).encode() if data is not None else None,headers=headers)
        try:
            with self.opener.open(request,timeout=12) as response:
                result=response.read(MAX_BYTES+1)
                if len(result)>MAX_BYTES: raise ValueError("Response size exceeded safely configured limit")
                return result.decode(response.headers.get_content_charset() or "utf-8",errors="replace")
        finally: self.last=time.monotonic()
    def permitted(self,url):
        s=urlsplit(url); origin=f"{s.scheme}://{s.netloc}"
        if origin not in self.robots:
            rp=RobotFileParser()
            try: rp.parse(self.raw(origin+"/robots.txt").splitlines())
            except HTTPError as ex:
                if ex.code in (404,410): rp.parse([])
                else: raise
            self.robots[origin]=rp
        if not self.robots[origin].can_fetch(UA,url):
            raise PermissionError("robots.txt disallows automated reading")
        delay=self.robots[origin].crawl_delay(UA) or self.robots[origin].crawl_delay("*")
        if delay and delay>10: raise PermissionError("Respecting source crawl delay; use manual portal")
        if delay and time.monotonic()-self.last<delay: time.sleep(delay-(time.monotonic()-self.last))
    def html(self,url):
        self.permitted(url)
        return page(self.raw(url))
    def api(self,url,data=None,check_robots=False):
        if check_robots: self.permitted(url)
        return json.loads(self.raw(url,data))

def job_ld(p):
    pending=list(p.ld)
    while pending:
        x=pending.pop(0)
        if isinstance(x,list): pending.extend(x)
        elif isinstance(x,dict):
            if "JobPosting" in (x.get("@type") if isinstance(x.get("@type"),list) else [x.get("@type")]): return x
            pending.extend(v for v in x.values() if isinstance(v,(list,dict)))
    return {}

def structured_loc(obj):
    locations=obj.get("jobLocation",[]) or []
    if isinstance(locations,dict): locations=[locations]
    values=[]
    for l in locations:
        if not isinstance(l,dict): continue
        a=l.get("address",{})
        if isinstance(a,dict):
            values.append(list_text([a.get("addressLocality"),a.get("addressRegion"),a.get("addressCountry")]))
        elif isinstance(a,str): values.append(a)
    if str(obj.get("jobLocationType","")).upper()=="TELECOMMUTE":
        requirements=obj.get("applicantLocationRequirements",[])
        if isinstance(requirements,dict): requirements=[requirements]
        values.append("Remote " + list_text([r.get("name","") for r in requirements if isinstance(r,dict)]))
    return list_text(values)

def page_job(e,p,url,title,loc=""):
    ld=job_ld(p); description=plain(ld.get("description","")) if ld else p.text
    if not description or len(description)<100: return None
    if re.search(r"\b(?:job (?:is no longer available|has expired|has been filled)|position (?:is no longer available|has been filled)|no longer accepting applications)\b",p.text[:2500],re.I): return None
    posted=official_date(ld.get("datePosted"))
    closing=official_date(ld.get("validThrough"))
    if not posted:
        m=re.search(r"(?:\bdate posted\b|\bposting date\b|\bopen date\b|\bposted on\b|^Date:)\s*:?\s*(\d{1,2}/\d{1,2}/\d{2,4}|[A-Z][a-z]+ \d{1,2}, \d{4}|\d{4}-\d{2}-\d{2})",p.text,re.I|re.M)
        if m: posted=official_date(m.group(1))
    if not closing:
        m=re.search(r"\b(?:closing date|close date|end date|application deadline)\s*:?\s*(\d{1,2}/\d{1,2}/\d{2,4}|[A-Z][a-z]+ \d{1,2}, \d{4}|\d{4}-\d{2}-\d{2})",p.text,re.I)
        if m: closing=official_date(m.group(1))
    loc=structured_loc(ld) or loc
    if not loc:
        m=re.search(r"\b(?:job location city|location|campus)\s*:?\s*\n?([^\n]{2,120})",p.text,re.I)
        if m: loc=m.group(1)
    # Only use a local location when the posting actually states it.
    if not loc:
        m=re.search(r"\b(?:Austin|San Marcos|Round Rock|San Antonio),?\s*(?:TX|Texas)\b",p.text,re.I)
        if m: loc=m.group(0)
    if not loc: loc="Not stated"
    employment=ld.get("employmentType","")
    if isinstance(employment,list): employment=list_text(employment)
    if not employment:
        m=re.search(r"\b(full[- ]time|part[- ]time|contract-to-hire|contract position|temporary)\b",p.text,re.I)
        if m: employment=m.group(1)
    return Job(e.name,e.sector,ld.get("title") or title,loc,str(employment or "Not stated"),description,url,e.adapter,url,posted,"Employer posted date" if posted else "Unknown",checked=stamp(),closing=closing)

def interesting(title, loc):
    return bool(ROLE.search(title)) and (location_bucket(loc) != "Outside target" or not loc or loc=="Not stated")

def greenhouse(e,c):
    payload=c.api(f"https://boards-api.greenhouse.io/v1/boards/{e.key}/jobs?content=true")
    items=payload["jobs"]; out=[]; attempted=0; partial=False
    for x in items:
        title=x.get("title",""); loc=(x.get("location") or {}).get("name","")
        if not interesting(title,loc): continue
        url=x.get("absolute_url","")
        if not url.startswith("https://"): continue
        desc=plain(x.get("content",""))
        posted=official_date(x.get("first_published"))
        kind="Employer first published" if posted else "Unknown"
        closing=""
        # Greenhouse updated_at is NOT an original posting date.
        if not posted and attempted<8 and urlsplit(url).hostname in {"job-boards.greenhouse.io","boards.greenhouse.io"}:
            attempted+=1
            try:
                ld=job_ld(c.html(url))
                posted=official_date(ld.get("datePosted"))
                if posted: kind="Employer posted date"
                closing=official_date(ld.get("validThrough"))
            except Exception:
                partial=True
        employment=""
        m=re.search(r"\b(full[- ]time|part[- ]time|contract-to-hire|contract position)\b",desc,re.I)
        if m: employment=m.group(1)
        out.append(Job(e.name,e.sector,title,loc,employment or "Not stated",desc,url,"Greenhouse",str(x.get("id",url)),posted,kind,official_date(x.get("updated_at")),checked=stamp(),closing=closing))
    return out,len(items),"Date detail incomplete" if partial else "Board returned"

def ashby(e,c):
    items=c.api(f"https://api.ashbyhq.com/posting-api/job-board/{e.key}?includeCompensation=true")["jobs"]
    out=[]
    for x in items:
        title=x.get("title",""); loc=x.get("location","")
        loc=list_text([loc]+[z.get("location","") for z in x.get("secondaryLocations",[]) if isinstance(z,dict)])
        arrangement=x.get("workplaceType","") or ("Remote" if x.get("isRemote") else "")
        if not interesting(title,f"{loc} {arrangement}"): continue
        if x.get("isListed") is False: continue
        url=x.get("applyUrl") or x.get("jobUrl","")
        if not url.startswith("https://"): continue
        posted=official_date(x.get("publishedAt"))
        salary=(x.get("compensation") or {}).get("compensationTierSummary","")
        out.append(Job(e.name,e.sector,title,loc,x.get("employmentType") or "Not stated",x.get("descriptionPlain") or plain(x.get("descriptionHtml","")),url,"Ashby",x.get("jobUrl",url),posted,"Employer last published (may be repost)" if posted else "Unknown",arrangement=arrangement,salary=salary or "",checked=stamp()))
    return out,len(items),"Board returned"

def lever(e,c):
    items=c.api(f"https://api.lever.co/v0/postings/{e.key}?mode=json")
    if not isinstance(items,list): raise ValueError("Unexpected Lever response")
    out=[]
    for x in items:
        cat=x.get("categories") or {}; title=x.get("text","")
        loc=list_text([cat.get("location")]+(cat.get("allLocations") or []))
        arrangement=x.get("workplaceType","")
        if not interesting(title,f"{loc} {arrangement}"): continue
        url=x.get("applyUrl") or x.get("hostedUrl","")
        if not url.startswith("https://"): continue
        desc="\n".join([x.get("descriptionPlain","") or plain(x.get("description",""))]+[str(s.get("text",""))+"\n"+plain(s.get("content","")) for s in x.get("lists",[])]+[x.get("additionalPlain","")])
        # Lever createdAt is record creation, not a verified posting timestamp.
        out.append(Job(e.name,e.sector,title,loc,cat.get("commitment") or "Not stated",desc,url,"Lever",str(x.get("id",url)),arrangement=arrangement,checked=stamp(),salary=x.get("salaryDescriptionPlain","") or ""))
    return out,len(items),"Board returned; original dates unavailable"

def workday(e,c):
    origin="https://"+urlsplit(e.portal).netloc
    tenant=urlsplit(e.portal).hostname.split(".")[0]
    base=f"{origin}/wday/cxs/{tenant}/{e.key}"
    found={}; raw=0; capped=False
    # Public career-site read endpoint; stop on denial/rate limiting. Query-limited,
    # never claim full tenant coverage.
    for search in QUERY_TERMS:
        for offset in (0,20):
            data=c.api(base+"/jobs",{"appliedFacets":{},"limit":20,"offset":offset,"searchText":search},True)
            items=data["jobPostings"]; raw+=len(items)
            for x in items:
                title=x.get("title",""); loc=x.get("locationsText",""); path=x.get("externalPath","")
                if path.startswith("/job/") and interesting(title,loc): found[path]=x
            if offset+len(items)>=data.get("total",len(items)) or len(items)<20: break
            if offset==20: capped=True
    out=[]
    def sort(x):
        return (0 if location_bucket(x[1].get("locationsText",""))=="Austin metro" else 1, x[1].get("postedOn","")!="Posted Today")
    for path,x in sorted(found.items(),key=sort)[:MAX_DETAIL]:
        d=c.api(base+path,check_robots=True)["jobPostingInfo"]
        desc=plain(d.get("jobDescription",""))
        if not desc: continue
        posted=official_date(d.get("datePosted"))
        kind="Employer posted date"
        if not posted:
            posted=relative_day(d.get("postedOn") or x.get("postedOn"))
            kind="Employer displayed relative day" if posted else "Unknown"
        loc=list_text([d.get("location") or x.get("locationsText")]+(d.get("additionalLocations") or []))
        url=d.get("externalUrl") or f"{origin}/en-US/{e.key}{path}"
        if not str(url).startswith("https://"): continue
        out.append(Job(e.name,e.sector,d.get("title") or x.get("title",""),loc,d.get("timeType") or "Not stated",desc,url,"Workday",d.get("jobReqId") or path,posted,kind,arrangement=d.get("remoteType","") or "",checked=stamp(),closing=official_date(d.get("endDate"))))
    return out,raw,"Partial search (keyword and detail limits)" if capped or len(found)>MAX_DETAIL else "Keyword search (not complete board)"

def amazon(e,c):
    out={}; count=0
    for q in ("analyst","analytics","reporting","business intelligence","data engineer"):
        endpoint="https://www.amazon.jobs/en/search.json?"+urlencode({"base_query":q,"loc_query":"Austin, TX, USA","offset":0,"result_limit":25,"sort":"recent"})
        results=c.api(endpoint,check_robots=True)["jobs"]
        for x in results:
            count+=1
            title=x.get("title","")
            loc=list_text([x.get("city"),x.get("state"),x.get("country_code"),x.get("location")])
            if not interesting(title,loc): continue
            path=x.get("job_path","")
            if not path.startswith("/en/jobs/"): continue
            description=plain(x.get("description",""))+"\nRequired Qualifications\n"+plain(x.get("basic_qualifications",""))+"\nPreferred Qualifications\n"+plain(x.get("preferred_qualifications",""))
            posted=official_date(x.get("posted_date"))
            key=str(x.get("id_icims") or path)
            out[key]=Job(e.name,e.sector,title,loc,x.get("job_type") or "Not stated",description,urljoin(e.portal,path),"Amazon Jobs",key,posted,"Employer posted date" if posted else "Unknown",checked=stamp())
    return list(out.values()),count,"Partial keyword / location searches; first page only"

def html_board(e,c):
    if e.adapter=="sap":
        urls=[e.portal+"?"+urlencode({"q":q,"locationsearch":"Austin"}) for q in ("analyst","reporting","analytics","data")]
        pattern=r"/(?:[^/]+/)?job/"
    elif e.adapter=="peopleadmin":
        urls=[e.portal+"?"+urlencode({"query":q}) for q in ("analyst","data","reporting","analytics")]
        pattern=r"/postings/\d+"
    elif e.adapter=="heb":
        urls=[e.portal+"?"+urlencode({"keywords":q}) for q in ("analyst","analytics","reporting","data")]
        pattern=r"/jobs/\d+"
    else:
        urls=[e.portal]
        pattern=r"/jobs/\d+"
    found={}; links_count=0
    for url in urls:
        p=c.html(url)
        for href,label in p.links:
            linked=urljoin(url,href)
            if urlsplit(linked).hostname!=urlsplit(url).hostname: continue
            if not re.search(pattern,urlsplit(linked).path,re.I): continue
            links_count+=1
            if ROLE.search(label):
                linked=linked.split("?")[0]
                found[linked]=label.strip()
    if not links_count:
        raise ValueError("No recognizable job links in employer HTML (may be JavaScript-only or empty).")
    out=[]; failures=0
    for url,title in list(found.items())[:MAX_DETAIL]:
        try:
            j=page_job(e,c.html(url),url,title)
            if j: out.append(j)
            else: failures+=1
        except (HTTPError,PermissionError):
            # Stop requesting when source access is restricted.
            raise
        except Exception:
            failures+=1
    return out,links_count,"Partial HTML search; " + str(failures)+" detail failures (keyword / pagination limits)"

ADAPTERS={"greenhouse":greenhouse,"ashby":ashby,"lever":lever,"workday":workday,"sap":html_board,"peopleadmin":html_board,"heb":html_board,"applicantpro":html_board,"amazon":amazon}

def stated_pay(description):
    m=re.search(r"\b(?:USD\s*)?\$[0-9][0-9,.]*(?:[kK])?\s*(?:[-–—]|to)\s*(?:USD\s*)?\$?[0-9][0-9,.]*(?:[kK])?\s*(?:(?:per|/)\s*(?:year|yr|hour|hr|month|mo)|annually|hourly)?",description,re.I)
    if not m: return ""
    context=description[max(0,m.start()-90):m.end()+90]
    if not re.search(r"\b(?:salary|compensation|pay range|base pay|base salary|per hour|hourly|annually)\b",context,re.I): return ""
    return m.group(0).strip()

def scan_one(e):
    report={"Employer":e.name,"Sector":e.sector,"Adapter":e.adapter,"Portal":e.portal,"Status":"Not attempted","Found":0,"Examined":0,"Note":"","Checked":""}
    if e.adapter=="manual":
        report.update(Status="Manual portal",Note="No confirmed automated adapter. Open employer page directly.")
        return [],report
    try:
        rows,raw,note=ADAPTERS[e.adapter](e,Client())
        rows=[j for j in rows if not closed(j)]
        for j in rows:
            if not j.salary: j.salary=stated_pay(j.description)
        report.update(Status="Partial" if any(w in note for w in ("Partial","incomplete","not complete")) else "Read OK",Found=len(rows),Examined=raw,Note=note,Checked=stamp())
        return rows,report
    except HTTPError as ex:
        report.update(Status="Blocked / throttled" if ex.code in (401,403,429) else "Source error",Note=f"HTTP {ex.code}. No vacancy conclusion possible.",Checked=stamp())
    except PermissionError as ex:
        report.update(Status="Restricted",Note=str(ex),Checked=stamp())
    except Exception as ex:
        report.update(Status="Source error",Note=(str(ex) or type(ex).__name__)[:180],Checked=stamp())
    return [],report

def scan_all(employers, progress=None):
    jobs=[]; reports=[]
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures={pool.submit(scan_one,e):e for e in employers}
        for i,f in enumerate(as_completed(futures),1):
            rows,rep=f.result()
            jobs.extend(rows); reports.append(rep)
            if progress: progress(i,len(employers))
    dedup={}
    for j in jobs:
        key=(j.employer,j.job_id)
        dedup[key]=j
    return list(dedup.values()),sorted(reports,key=lambda x:(x["Sector"],x["Employer"]))
