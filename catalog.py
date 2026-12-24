"""Employer-owned sources only. Entries are candidates until a successful runtime scan."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Employer:
    name: str
    sector: str
    adapter: str
    portal: str
    key: str = ""
    local: bool = False

def gh(name, sector, slug, local=False):
    return Employer(name, sector, "greenhouse", f"https://job-boards.greenhouse.io/{slug}", slug, local)

def ash(name, sector, slug, local=False):
    return Employer(name, sector, "ashby", f"https://jobs.ashbyhq.com/{slug}", slug, local)

def lever(name, sector, slug, local=False):
    return Employer(name, sector, "lever", f"https://jobs.lever.co/{slug}", slug, local)

def wd(name, sector, host, site, local=False):
    return Employer(name, sector, "workday", f"https://{host}/en-US/{site}", site, local)

def html(name, sector, url, kind, local=True):
    return Employer(name, sector, kind, url, "", local)

def manual(name, sector, url, local=True):
    return Employer(name, sector, "manual", url, "", local)

GOV = "Government"
UNI = "Universities & research"
RET = "Retail & consumer goods"
TECH = "Technology & manufacturing"
START = "Startups & growth companies"
HEALTH = "Healthcare & insurance"
PET = "Pet & veterinary"
NON = "Nonprofits"
FIN = "Banking & fintech"
CONS = "Consulting & staffing"

EMPLOYERS = (
    html("Texas HHSC / DSHS / DFPS", GOV, "https://careers.hhs.texas.gov/search/", "sap"),
    manual("Texas CAPPS (state agencies)", GOV, "https://capps.taleo.net/careersection/403/jobsearch.ftl"),
    wd("City of Austin", GOV, "austintexas.wd5.myworkdayjobs.com", "COA_Careers", True),
    manual("Travis County", GOV, "https://www.governmentjobs.com/careers/traviscounty"),
    manual("Williamson County", GOV, "https://www.governmentjobs.com/careers/williamsonco"),
    manual("City of Round Rock", GOV, "https://www.governmentjobs.com/careers/roundrock"),
    manual("City of San Marcos", GOV, "https://www.governmentjobs.com/careers/sanmarcostx"),
    manual("City of San Antonio", GOV, "https://www.governmentjobs.com/careers/sanantoniotx"),
    wd("UT Austin", UNI, "utaustin.wd1.myworkdayjobs.com", "UTstaff", True),
    wd("Austin Community College", UNI, "austincc.wd1.myworkdayjobs.com", "External", True),
    html("Texas State University", UNI, "https://jobs.hr.txstate.edu/postings/search", "peopleadmin"),
    html("St. Edward's University", UNI, "https://stedwards.applicantpro.com/iframe/", "applicantpro"),
    manual("UT System", UNI, "https://www.utsystem.edu/offices/human-resources/careers"),
    manual("Concordia University Texas", UNI, "https://www.concordia.edu/resources/human-resources/"),
    manual("University of Texas at San Antonio", UNI, "https://www.utsa.edu/hr/employment/"),
    manual("Texas A&M University", UNI, "https://jobs.tamu.edu/", False),
    manual("RTI International", UNI, "https://www.rti.org/careers", False),
    gh("American Institutes for Research", UNI, "americaninstitutesforresearch", True),
    html("H-E-B", RET, "https://careers.heb.com/corporate/jobs", "heb"),
    manual("Whole Foods Market", RET, "https://careers.wholefoodsmarket.com/"),
    gh("Four Hands", RET, "fourhands", True),
    wd("YETI", RET, "yeticoolers.wd5.myworkdayjobs.com", "YETI", True),
    manual("Target", RET, "https://corporate.target.com/careers"),
    manual("Walmart", RET, "https://careers.walmart.com/"),
    wd("Applied Materials", TECH, "amat.wd1.myworkdayjobs.com", "External", True),
    wd("NXP", TECH, "nxp.wd3.myworkdayjobs.com", "careers", True),
    manual("Dell Technologies", TECH, "https://jobs.dell.com/"),
    manual("AMD", TECH, "https://careers.amd.com/"),
    manual("Apple", TECH, "https://jobs.apple.com/en-us/search"),
    manual("Samsung Austin Semiconductor", TECH, "https://semiconductor.samsung.com/us/careers/"),
    manual("IBM", TECH, "https://www.ibm.com/careers/search"),
    manual("Tesla", TECH, "https://www.tesla.com/careers/search"),
    html("Amazon / AWS", TECH, "https://www.amazon.jobs/en/search", "amazon"),
    manual("Oracle", TECH, "https://careers.oracle.com/"),
    gh("Braze", TECH, "braze", True),
    gh("Cloudflare", TECH, "cloudflare", True),
    gh("Datadog", TECH, "datadog"),
    gh("GitLab", TECH, "gitlab"),
    gh("Stripe", FIN, "stripe", True),
    gh("Self Financial", FIN, "selffinancial", True),
    gh("Affirm", FIN, "affirm"),
    gh("Robinhood", FIN, "robinhood"),
    gh("Chime", FIN, "chime"),
    gh("SoFi", FIN, "sofi"),
    wd("Q2", FIN, "q2ebanking.wd5.myworkdayjobs.com", "Q2", True),
    manual("Charles Schwab", FIN, "https://www.schwabjobs.com/"),
    manual("Frost Bank", FIN, "https://www.frostbank.com/careers"),
    manual("USAA", FIN, "https://www.usaajobs.com/"),
    wd("Dimensional Fund Advisors", FIN, "dimensional.wd5.myworkdayjobs.com", "DFA_Careers", True),
    ash("Saronic", START, "saronic", True),
    ash("Base Power Company", START, "base-power", True),
    ash("Casa", START, "casa", True),
    ash("Listen Labs", START, "listenlabs", True),
    gh("Flock Safety", START, "flocksafety"),
    ash("OpenAI", START, "openai"),
    ash("Hex", START, "hex"),
    gh("ClickHouse", START, "clickhouse"),
    gh("Airtable", START, "airtable"),
    gh("Notion", START, "notion"),
    gh("Miro", START, "miro", True),
    gh("New Relic", TECH, "newrelic"),
    gh("Samsara", TECH, "samsara"),
    gh("Toast", RET, "toast"),
    gh("Instacart", RET, "instacart"),
    ash("Vetcove", PET, "vetcove"),
    lever("Rover", PET, "rover"),
    gh("Lemonade", PET, "lemonade"),
    manual("Emancipet", PET, "https://emancipet.org/careers/"),
    manual("Austin Pets Alive!", PET, "https://www.austinpetsalive.org/about/careers/open-positions"),
    manual("Trupanion", PET, "https://www.trupanion.com/about/careers", False),
    manual("Petco", PET, "https://careers.petco.com/"),
    manual("PetSmart", PET, "https://careers.petsmart.com/"),
    gh("PerfectServe", HEALTH, "perfectserve"),
    wd("Centene", HEALTH, "centene.wd5.myworkdayjobs.com", "Centene_External"),
    wd("Premier", HEALTH, "premierinc.wd1.myworkdayjobs.com", "external_professional"),
    wd("Sarah Cannon Research Institute", HEALTH, "mckesson.wd3.myworkdayjobs.com", "scri_careers"),
    lever("Aledade", HEALTH, "aledade", True),
    gh("Garner Health", HEALTH, "garnerhealth"),
    gh("Alma", HEALTH, "alma"),
    gh("Rula", HEALTH, "rula"),
    gh("Talkspace", HEALTH, "talkspace"),
    gh("Sword Health", HEALTH, "swordhealth"),
    gh("Carrot Fertility", HEALTH, "carrotfertility"),
    gh("Elation Health", HEALTH, "elationhealth"),
    gh("Included Health", HEALTH, "includedhealth"),
    manual("UnitedHealth Group / Optum", HEALTH, "https://careers.unitedhealthgroup.com/"),
    manual("Ascension", HEALTH, "https://jobs.ascension.org/"),
    manual("Baylor Scott & White", HEALTH, "https://jobs.bswhealth.com/"),
    manual("St. David's HealthCare / HCA", HEALTH, "https://careers.hcahealthcare.com/"),
    manual("American Red Cross", NON, "https://www.redcross.org/about-us/careers.html", False),
    manual("Central Texas Food Bank", NON, "https://www.centraltexasfoodbank.org/about-us/careers"),
    manual("United Way for Greater Austin", NON, "https://www.unitedwayaustin.org/careers/"),
    manual("Goodwill Central Texas", NON, "https://www.goodwillcentraltexas.org/careers/"),
    manual("Habitat for Humanity Austin", NON, "https://austinhabitat.org/"),
    gh("Great Minds", NON, "greatminds"),
    gh("Wikimedia Foundation", NON, "wikimedia"),
    manual("Deloitte", CONS, "https://apply.deloitte.com/careers"),
    manual("Accenture", CONS, "https://www.accenture.com/us-en/careers/jobsearch"),
    manual("TEKsystems", CONS, "https://careers.teksystems.com/"),
    manual("Randstad USA", CONS, "https://www.randstadusa.com/jobs/"),
    manual("Robert Half", CONS, "https://www.roberthalf.com/us/en/jobs"),
    manual("Kforce", CONS, "https://www.kforce.com/find-work/"),
    manual("Insight Global", CONS, "https://jobs.insightglobal.com/"),
    manual("TCS", CONS, "https://www.tcs.com/careers"),
    manual("Infosys", CONS, "https://www.infosys.com/careers/"),
    manual("Cognizant", CONS, "https://careers.cognizant.com/"),
    manual("Capgemini", CONS, "https://www.capgemini.com/careers/"),
)
