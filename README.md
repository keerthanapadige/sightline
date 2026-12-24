# Sightline

Employer-source career search for Austin, San Antonio and US-remote analytical roles. This is a first working prototype, not a comprehensive job-search service.

## Run

Use the existing Streamlit Community Cloud deployment or run locally using the template's dependencies:

```bash
uv sync
uv run streamlit run streamlit_app.py
```

Start a scan from the sidebar, choose Austin/Texas priority or all configured employers, and review the **Employer coverage** screen. The first version is intentionally zero-key. No external LLM, third-party job feed or fake example vacancies are used. No paid service or API is required.

## What is implemented

- Curated employer-source registry in `catalog.py`: corporations, startups, universities, public agencies, financial services, healthcare, pet businesses, nonprofits and staffing.
- Public ATS board readers for Greenhouse, Ashby and Lever; limited public career-site read adapters for Workday, Amazon Jobs, Texas HHSC/DSHS/DFPS (SAP), Texas State University (PeopleAdmin), H-E-B and St. Edward's. All are candidates until read successfully at runtime. Source restrictions, errors, missing markup and incomplete keyword searches remain visible.
- A separate manual-portal directory and pasted-description evaluation. Manual results never masquerade as verified search results.
- Employer-listed dates with provenance. Greenhouse updates and Lever record creation are not treated as job posting dates. Ashby's last published date is explicitly identified as potentially a repost. Date-only records are not assigned invented times.
- Conservative matching based on explicit experience, skills, specialized domain requirements, title level, job type, work authorization signals and location; no invented match percentage.
- Editable profile and DOCX/TXT skill suggestions, session-only application tracker with CSV download. No resume upload is required.

## Important limits

- **This is not a complete or verified coverage list.** Every adapter and board path needs real hosting-environment validation. Manual-only sources include CAPPS, GovernmentJobs, some retail and consulting portals. Public site adapters have query/detail limits and honor robots directives; they may be inaccessible. Do not circumvent employer restrictions. Confirm each source's terms and permission before expanding/publicizing automated extraction.
- The app scans on demand, not continuously. Public results are cached for 30 minutes. Streamlit may sleep and reset session state.
- Original posting dates, employment type, salary or state eligibility may be unknown. Use the corresponding review categories rather than assuming qualification.
- Match rules cover selected common qualifications, not arbitrary natural language or every certification. Degree/experience alternatives and complex requirements need human review. Treat High priority as a shortlist suggestion, not proof of eligibility.
- US remote may have state-specific restrictions; read the official posting. Listing presence at scan is not proof the apply button remains open.
- No personal information is embedded in this repository. Profiles and uploaded resume bytes are held within the browser's Streamlit session and not intentionally saved to disk or shared as scan-cache keys. Do not commit private resumes or secrets. Accounts, persistent storage and scheduled scans are future work.
- No migration of the prior Google AI Studio catalog/database was attempted because its exported files were not provided.

## Tests

```bash
python -m unittest -v test_sightline
```

Tests use synthetic records; they cover source/date provenance, qualification gaps and location rules without claiming live jobs.

## API references

- [Ashby public job postings](https://developers.ashbyhq.com/docs/public-job-posting-api)
- [Greenhouse Job Board API](https://developers.greenhouse.io/job-board.html)
- [Lever public postings API](https://github.com/lever/postings-api)

The non-documented career-site read adapters are best-effort and may stop working. Status reports must not be interpreted as evidence of zero jobs when a portal was not read.
