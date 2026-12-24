import unittest
from datetime import datetime, timedelta
from discovery import Job, CT, in_window, official_date, relative_day, page, job_ld, greenhouse, ashby, scan_one, page_job, closed
from matching import Profile, match_job, location_bucket
from catalog import EMPLOYERS, Employer

def job(title="Data Analyst",description="",location="Austin, TX",employment="Full-time",**kwargs):
    return Job("Fixture employer","Technology",title,location,employment,description,"https://example.org/job/1","Fixture","1",**kwargs)

class Tests(unittest.TestCase):
    def test_catalog(self):
        self.assertEqual(len(EMPLOYERS),len({e.name for e in EMPLOYERS}))
        self.assertTrue({"Government","Universities & research","Pet & veterinary","Nonprofits","Consulting & staffing"} <= {e.sector for e in EMPLOYERS})
    def test_experience_not_overwritten(self):
        j=job("Senior Financial Analyst","Required Qualifications\n4–7 years of experience in financial analysis.\nAt least 2 years of experience in B2B SaaS.\nExcel and SQL.\nResponsibilities\nBuild reporting dashboards and analyze data for finance and operations teams.")
        result=match_job(j,Profile())
        self.assertEqual(result["minimum"],4)
        self.assertIn(result["tier"],{"Stretch","Excluded"})
    def test_preferred_does_not_raise_minimum(self):
        j=job(description="Required Qualifications\n2 years of data analysis experience.\nSQL, Excel and Power BI.\nPreferred Qualifications\n5 years of experience in healthcare.\nResponsibilities\nCreate reporting dashboards and data validation checks and communicate the results to stakeholders and business partners.")
        result=match_job(j,Profile())
        self.assertEqual(result["minimum"],2)
        self.assertEqual(result["tier"],"High priority")
    def test_specialized_gap(self):
        j=job("Claims Data Analyst","Required Qualifications\n2 years of experience in Medicaid or healthcare claims.\nSQL and Excel.\nResponsibilities\nBuild dashboards, analyze data and prepare recurring reports for payment teams and stakeholders.")
        self.assertNotEqual(match_job(j,Profile())["tier"],"High priority")
    def test_senior(self):
        j=job("Senior Data Analyst","Required Qualifications\n2 years of experience in data analysis.\nSQL and Excel.\nResponsibilities\nBuild dashboards and analyze data to improve the quality of reporting and provide management with detailed findings.")
        self.assertEqual(match_job(j,Profile())["tier"],"Stretch")
    def test_location(self):
        self.assertEqual(location_bucket("Remote-GA"),"Remote — verify states")
        self.assertEqual(location_bucket("US Remote"),"US remote")
        self.assertEqual(location_bucket("Round Rock, TX"),"Austin metro")
        self.assertEqual(location_bucket("San Antonio, Texas"),"San Antonio")
        self.assertEqual(location_bucket("US Remote",description="Available in all states except Texas"),"Outside target")
    def test_date(self):
        now=datetime(2026,12,24,14,tzinfo=CT)
        j=job(posted="",updated=now.isoformat())
        self.assertFalse(in_window(j,"Last 24h",now))
        self.assertTrue(in_window(j,"Unverified date",now))
        j.posted="2026-12-24"
        self.assertTrue(in_window(j,"Today",now))
        self.assertFalse(in_window(j,"Last 5h",now))
        j.posted="2026-12-23"
        self.assertFalse(in_window(j,"Last 24h",now))
        self.assertTrue(in_window(j,"Last 48h",now))
        j.posted=(now-timedelta(hours=23)).isoformat()
        self.assertTrue(in_window(j,"Last 24h",now))
        j.posted=(now+timedelta(hours=1)).isoformat()
        self.assertFalse(in_window(j,"Today",now))
        self.assertEqual(relative_day("Posted 30+ Days Ago",now.date()),"")
    def test_closing(self):
        now=datetime(2026,12,24,14,tzinfo=CT)
        self.assertTrue(closed(job(closing="2026-12-23"),now))
    def test_greenhouse_update_not_posted(self):
        class Fake:
            def api(self,*args,**kwargs):
                return {"jobs":[{"title":"Data Analyst","location":{"name":"Austin, TX"},"id":1,"absolute_url":"https://job-boards.greenhouse.io/test/jobs/1","content":"<p>SQL and Excel</p>","updated_at":"2026-12-24T01:00:00Z"}]}
            def html(self,*args): return page("<html>No structured date</html>")
        jobs,_,_=greenhouse(Employer("Fixture","Technology","greenhouse","https://job-boards.greenhouse.io/test","test"),Fake())
        self.assertEqual(jobs[0].posted,"")
        self.assertTrue(jobs[0].updated)
    def test_ashby_republish_label(self):
        class Fake:
            def api(self,*args,**kwargs):
                return {"jobs":[{"title":"Data Analyst","location":"Remote, United States","employmentType":"FullTime","descriptionPlain":"SQL","publishedAt":"2026-12-24T01:00:00Z","jobUrl":"https://jobs.ashbyhq.com/test/1","applyUrl":"https://jobs.ashbyhq.com/test/1/application"}]}
        rows,_,_=ashby(Employer("Fixture","Technology","ashby","https://jobs.ashbyhq.com/test","test"),Fake())
        self.assertIn("may be repost",rows[0].date_kind)
    def test_manual_not_verified(self):
        j=job(description="Required Qualifications\n2 years of experience in data analysis.\nSQL and Excel.\nResponsibilities\nDevelop dashboards and data-driven reporting for stakeholders throughout the organization, including weekly and monthly tracking.")
        j.source="Manual"
        self.assertNotEqual(match_job(j,Profile())["tier"],"High priority")
    def test_citizenship(self):
        j=job(description="Required Qualifications\nUS citizenship required.\n2 years of data analysis experience.\nSQL and Power BI.")
        self.assertEqual(match_job(j,Profile())["tier"],"Excluded")
    def test_manual_source(self):
        rows,rep=scan_one(Employer("Fixture","Government","manual","https://example.org/"))
        self.assertEqual(rows,[])
        self.assertEqual(rep["Status"],"Manual portal")
    def test_jsonld(self):
        p=page('<script type="application/ld+json">{"@type":"JobPosting","datePosted":"2026-12-22","title":"Data Analyst","description":"<p>SQL, Power BI and Excel reporting. This is a job description with details on the employer responsibilities and qualification requirements.</p>","jobLocation":{"address":{"addressLocality":"Austin","addressRegion":"TX"}}}</script>')
        self.assertEqual(job_ld(p)["datePosted"],"2026-12-22")
        j=page_job(Employer("Fixture","Government","sap","https://example.org/"),p,"https://example.org/job/1","Data Analyst")
        self.assertEqual(j.posted,"2026-12-22")
        self.assertEqual(j.location,"Austin; TX")
if __name__=="__main__":
    unittest.main()
