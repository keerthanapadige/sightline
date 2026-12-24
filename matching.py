"""Conservative rule-based matching, not an ATS score or a probability."""
import re
from dataclasses import dataclass, field

SKILLS = {
    "SQL": r"\b(sql|t-sql|pl/sql|postgresql)\b",
    "Power BI": r"\bpower\s?bi\b",
    "Tableau": r"\btableau\b",
    "Excel": r"\bexcel\b",
    "Python": r"\bpython\b",
    "DAX": r"\bdax\b",
    "Power Query": r"\bpower query\b",
    "AWS": r"\b(aws|amazon web services)\b",
    "Athena": r"\bathena\b",
    "QuickSight": r"\bquicksight\b",
    "Snowflake": r"\bsnowflake\b",
    "dbt": r"\bdbt\b",
    "Git": r"\b(git|github)\b",
    "Data modeling": r"\bdata modell?ing\b|\bstar schema\b",
    "Data validation": r"\b(data validation|data quality|reconciliation)\b",
    "Reporting": r"\b(reporting|dashboards?|visualizations?)\b",
    "Requirements gathering": r"\b(requirements gathering|gather requirements|business requirements)\b",
    "R": r"\bR programming\b|\bPython\s*(?:or|/)\s*R\b",
    "SAS": r"\bsas\b",
    "Looker": r"\blooker\b",
    "Salesforce": r"\bsalesforce\b",
    "SAP": r"\bsap\b",
    "VBA": r"\bvba\b",
    "Airflow": r"\bairflow\b",
    "Databricks": r"\bdatabricks\b",
    "Azure": r"\bazure\b",
    "KQL": r"\bkql\b",
    "Alteryx": r"\balteryx\b",
    "Machine learning": r"\b(machine learning|predictive modeling)\b",
    "Financial modeling": r"\b(financial model(?:ing|ling)?|fp&a|financial planning and analysis)\b",
    "Budgeting": r"\b(budgeting|budget negotiation)\b",
    "Pricing": r"\b(pricing strategy|price elasticity|pricing analysis)\b",
    "ETL": r"\b(etl|elt|data pipelines)\b",
    "Spark": r"\b(pyspark|apache spark)\b",
    "Workday": r"\bworkday\b",
    "CRM": r"\bcrm\b",
    "Statistics": r"\b(statistics|statistical analysis)\b",
}
DOMAINS = {
    "Retail / CPG": r"\b(retail|consumer (?:goods|packaged goods)|cpg|merchandising)\b",
    "Healthcare / claims": r"\b(healthcare|medical claims|medicare|medicaid|clinical research|medical coding|hedis)\b",
    "Finance / FP&A": r"\b(fp&a|financial planning and analysis|financial analysis|financial modeling|accounting|gaap|audit experience|recurring revenue|b2b saas)\b",
    "Banking / compliance": r"\b(banking|fintech|fraud detection|aml|bsa|regulatory compliance|banking regulations)\b",
    "Procurement / supply chain": r"\b(procurement|strategic sourcing|supply chain|logistics)\b",
    "Government / public sector": r"\b(government|public sector|public administration)\b",
    "Higher education": r"\b(higher education|institutional research|university administration)\b",
    "Cybersecurity": r"\b(cybersecurity|incident response|malware|digital forensics)\b",
    "Manufacturing": r"\b(manufacturing|semiconductor|industrial automation)\b",
    "Sales operations": r"\b(sales operations|sales compensation|revenue operations|commission administration)\b",
}
ROLE = re.compile(r"\b(analyst|analytics|analytical|business intelligence|data engineer|data scientist|data quality|reporting|bi developer|decision support|institutional research|research data|data specialist|performance specialist|optimization specialist|operations specialist|pricing specialist|commercial performance|procurement specialist|report developer|data governance|business systems|category specialist|insights|benchmarking|materials project management)\b", re.I)
EVIDENCE = re.compile(r"\b(sql|excel|power\s?bi|tableau|dashboards?|reporting|data analys(?:is|t|tics)|data validation|data quality|kpi|metrics|data model|forecasting|statistical analysis|business intelligence)\b", re.I)
UNRELATED = re.compile(r"\b(solutions? architect|account executive|sales representative|customer service representative|customer support|help desk|software engineer|network engineer|nurse|driver|warehouse associate|security guard|offensive security|incident response|malware|adjunct|professor|recruiter)\b", re.I)
SENIOR = re.compile(r"\b(senior|sr\.?|lead|principal|staff|manager|director|head of|vice president|vp)\b", re.I)
YEARS = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(?:(?:to|[-–—])\s*\d+(?:\.\d+)?\s*)?\+?\s*(?:years?|yrs?)(?:\s+of)?\b", re.I)
PREFERRED = re.compile(r"\b(preferred|nice to have|a plus|desirable|bonus|advantageous|ideal but not required|not required)\b", re.I)
MANDATORY = re.compile(r"\b(required|minimum|must have|must possess|at least|experience with|experience in|experience working|proficien(?:t|cy)|knowledge of|familiarity with)\b", re.I)
PREF_HEAD = re.compile(r"^(preferred (?:qualifications|skills|experience)|nice to have|desired qualifications|bonus qualifications|what(?:'|’)s a plus)\s*:?$", re.I)
REQ_HEAD = re.compile(r"^(?:(?:minimum|required|basic|essential) (?:qualifications|requirements|skills|experience)|qualifications|requirements|what (?:you(?:'|’)ll need|we(?:'|’)re looking for)|education\s*(?:&|and|/)\s*experience)\s*:?$", re.I)
OTHER_HEAD = re.compile(r"^(?:benefits|compensation|about us|about the company|responsibilities|duties|what you(?:'|’)ll do|key responsibilities)\s*:?$", re.I)

@dataclass
class Profile:
    years: float = 2.5
    skills: set = field(default_factory=lambda: {"SQL","Power BI","Tableau","Excel","Python","Reporting","Data validation","Data modeling","Requirements gathering","AWS"})
    domains: set = field(default_factory=lambda: {"Retail / CPG"})
    degree: str = "Bachelor's"
    citizenship: bool = False
    clearance: bool = False
    professional_license: bool = False

def has(pattern, text):
    return bool(re.search(pattern, text, re.I))

def split_requirements(description):
    # Retain original lines for evidence; don't assume responsibilities are qualifications.
    required, preferred, ambiguous = [], [], []
    section = "other"
    for raw in description.splitlines():
        line = raw.strip(" \t•*-")
        if not line:
            continue
        heading, sep, rest = line.partition(":")
        if PREF_HEAD.fullmatch(heading.strip()):
            section = "preferred"
            line = rest.strip() if sep else ""
        elif REQ_HEAD.fullmatch(heading.strip()):
            section = "required"
            line = rest.strip() if sep else ""
        elif OTHER_HEAD.fullmatch(heading.strip()):
            section = "other"
            line = rest.strip() if sep else ""
        if not line:
            continue
        for fragment in re.split(r"(?<=[.!?])\s+(?=[A-Z])|;\s+(?=[A-Z0-9])", line):
            if (PREFERRED.search(fragment) and not re.search(r"\b(required|must have|minimum|at least)\b", fragment, re.I)) or section == "preferred":
                preferred.append(fragment)
            elif section == "required" or MANDATORY.search(fragment) or (YEARS.search(fragment) and "experience" in fragment.lower()):
                required.append(fragment)
            else:
                ambiguous.append(fragment)
    return required, preferred, ambiguous

def extract_skills(text):
    return {k for k,v in SKILLS.items() if has(v,text)}

def location_bucket(location, arrangement="", description=""):
    loc = f"{location} {arrangement}".lower()
    desc = description.lower()
    if has(r"\b(austin|round rock|cedar park|pflugerville|georgetown|leander|buda|kyle|bee cave|lakeway|west lake hills|hutto|san marcos|dripping springs|del valle|highland-campus|ut main campus)\b", loc):
        return "Austin metro"
    if "san antonio" in loc:
        return "San Antonio"
    remote = "remote" in loc or "home based" in loc or "home-based" in loc or "virtual" in loc
    if remote:
        # A remote state code is not nationwide. Explicit restriction in description wins.
        if has(r"(?:excluding|except|not (?:available|eligible) in)\s+(?:the state of\s+)?(?:texas|tx)\b", desc):
            return "Outside target"
        if has(r"\bremote[- ]tx\b|\btexas\b|\btx\b",loc):
            return "US remote"
        if has(r"\bremote[- ](?:ga|mo|nc|ny|ca|fl|wa|il|ma|pa|oh|va|co|az|nj|mi|mn|md|wi|or|ut|tn)\b",loc):
            return "Remote — verify states"
        if has(r"\b(?:united states|usa|us[- ]remote|remote[- ]us|remote - us)\b|\bu\.s\.|\bremote,?\s*us\b",loc):
            if has(r"\b(?:must reside|must be located|residency required|eligible states|limited to|only in the following states|based in [a-z]+ state)\b",desc):
                return "Remote — verify states"
            return "US remote"
        return "Remote — verify states"
    if has(r"\btexas\b|\btx\b",loc):
        return "Other Texas"
    return "Outside target"

def match_job(job, profile):
    title, desc = job.title, job.description
    loc = location_bucket(job.location,job.arrangement,desc)
    req, pref, unknown = split_requirements(desc)
    req_text = "\n".join(req)
    known = set(profile.skills)
    all_skills = extract_skills(desc + "\n" + title)
    matched = sorted(all_skills & known)
    evidence = []
    gaps = []
    hard = []
    years_evidence = []
    # Overall and specialist minima are separate evidence; a higher minimum cannot be
    # overwritten by a smaller specialist sub-requirement.
    for line in req:
        if re.search(r"\b(company|organization|founded|serving|history)\b",line,re.I) and not re.search(r"\bexperience\b",line,re.I):
            continue
        for m in YEARS.finditer(line):
            if re.search(r"\b(experience|working|professional|industry|role|employment|background|required|minimum)\b",line,re.I):
                years_evidence.append((float(m.group(1)),line[:400]))
    minimum = max((v for v,_ in years_evidence),default=None)
    relevant = bool(ROLE.search(title) or (EVIDENCE.search(title) and len(matched)>=2))
    if not relevant or UNRELATED.search(title):
        hard.append("Title / function is not a target analytics role.")
    if len(desc.strip()) < 180:
        gaps.append("Full employer description unavailable or too short.")
    if loc == "Outside target":
        hard.append("Outside selected Texas / US-remote market.")
    elif loc == "Remote — verify states":
        gaps.append("Texas remote eligibility is not confirmed.")
    if has(r"\b(internship|intern|volunteer|unpaid|part[- ]time|1099|commission only|seasonal)\b", job.employment + " " + title):
        hard.append("Employment type is outside the paid full-time / contract target.")
    if not job.employment or job.employment == "Not stated":
        gaps.append("Employment type not stated.")
    if has(r"\b(?:u\.?s\.?\s+citizen(?:ship)?(?:\s+is)?\s+required|requires?\s+(?:a\s+)?u\.?s\.?\s+citizen(?:ship)?|must be (?:a )?u\.?s\.?\s+citizen|only u\.?s\.? citizens)\b",desc) and not profile.citizenship:
        hard.append("Explicit US citizenship requirement.")
    if has(r"\b(?:active|current)\s+(?:(?:secret|top secret|ts/sci)\s+)?(?:security\s+)?clearance\b",req_text) and not profile.clearance:
        hard.append("Active clearance requirement.")
    elif has(r"\b(?:itar|export control|u\.?s\.? person|ability to obtain.*clearance)\b",desc) and not (profile.citizenship and profile.clearance):
        gaps.append("Export-control / clearance eligibility requires manual confirmation.")
    if not profile.professional_license and has(r"\b(?:active|valid|required)\s+(?:rn|cpa|cpc|nursing|professional engineer)\b|\b(?:rn|cpa|cpc)\s+(?:license|certification)\s+(?:is\s+)?required\b",req_text):
        hard.append("Required professional license / certification not confirmed.")
    if minimum is not None and minimum >= 5 and minimum > profile.years:
        hard.append(f"Required experience evidence: {minimum:g}+ years exceeds profile.")
    elif minimum is not None and minimum > profile.years:
        gaps.append(f"Experience gap: {minimum:g} years stated vs {profile.years:g}.")
    elif minimum is None:
        gaps.append("Minimum experience not explicit; must review qualifications.")
    if SENIOR.search(title):
        gaps.append("Senior / lead / management title — not automatically high priority.")
    if has(r"\b(master(?:'s|’s|s)|ph\.?d\.?|doctorate)\b",req_text) and profile.degree not in {"Master's","Doctorate"} and not has(r"\bor\b.*\b(bachelor|equivalent)\b|\bbachelor\b.*\bor\b",req_text):
        gaps.append("Graduate degree mentioned in requirements; verify alternative.")
    if profile.degree == "None" and has(r"\bbachelor",req_text) and "equivalent" not in req_text.lower():
        gaps.append("Bachelor's degree mentioned in requirements.")
    # Check alternatives within each requirement; record unmatched only when no
    # alternative is evidenced. Unknown specialized requirements remain manual.
    for line in req:
        listed = extract_skills(line)
        missing = listed - known
        if missing:
            alternative = bool(re.search(r"\b(?:or|one of|such as|e\.g\.)\b|/",line,re.I))
            if alternative and listed & known:
                evidence.append("Possible skill alternative: " + line[:260])
            else:
                gaps.append("Required skill check: " + ", ".join(sorted(missing)))
        # Only flag domain when a requirement actually speaks of experience or knowledge.
        if re.search(r"\b(experience|knowledge|expertise|background|familiarity)\b",line,re.I):
            for domain,pattern in DOMAINS.items():
                if domain not in profile.domains and has(pattern,line):
                    gaps.append("Domain experience to verify: " + domain)
    if not EVIDENCE.search(desc) or len(matched) < 2:
        gaps.append("Insufficient evidence of transferable analytics duties / skills.")
    if minimum is not None:
        evidence += [f"{v:g} years: {line}" for v,line in years_evidence[:8]]
    if matched:
        evidence.append("Skills mentioned in posting: " + ", ".join(matched))
    if job.source == "Manual":
        gaps.append("Pasted description has not been independently verified.")
    gaps = list(dict.fromkeys(gaps))
    hard = list(dict.fromkeys(hard))
    if hard:
        tier = "Excluded"
    elif SENIOR.search(title) or (minimum is not None and minimum > profile.years + .5):
        tier = "Stretch"
    elif not gaps and minimum is not None and minimum <= profile.years and len(matched)>=2:
        tier = "High priority"
    elif minimum is not None and minimum <= profile.years+.5 and len(matched)>=2 and all(x.startswith("Experience gap:") for x in gaps):
        tier = "Reasonable"
    else:
        tier = "Manual review"
    return {"tier":tier,"location":loc,"minimum":minimum,"skills":matched,"gaps":gaps,"hard":hard,"evidence":evidence,"required":req,"preferred":pref}
