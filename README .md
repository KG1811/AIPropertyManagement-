# AI PropertyOps Automation Platform

**Project demo video:** [Watch the project
walkthrough](https://youtu.be/Z7iBt2hCfZo)

**Project status: Local development version (not deployed)**

This project is an AI-assisted property operations platform built to
reduce the manual work involved in managing tenants, maintenance
requests, onboarding, leases and rent follow-ups. The application
currently runs on a local computer. It has not been deployed to a public
server, and it is not connected to a live property-management company's
systems.

The repository contains the application code, dashboard, workflow
exports, sample data, documentation and tests. This README explains what
is included, how to run it, and how someone can check the application.

------------------------------------------------------------------------

## 1. Project overview

Property teams often manage day-to-day work through spreadsheets, email,
chat messages and separate property-management tools. This can make it
difficult to track requests, follow up on deadlines, avoid duplicate
work and understand how operations are performing.

AI PropertyOps brings several common property-management activities into
one application. It provides a backend API, a web dashboard and workflow
automation components for maintenance, tenant onboarding, lease renewals
and rent reminders.

The current version is a working local MVP. It is intended for
demonstration, review and further integration. It should not be treated
as a production system or used with real tenant information until
deployment, security review and live integrations have been completed.

## 2. Current project status and scope

The work completed so far includes:

-   A FastAPI backend with versioned REST API routes.
-   Database models and migration support.
-   A local SQLite database option, with configuration support for
    PostgreSQL.
-   Authentication and role-related application structure.
-   Tenant, property, maintenance, onboarding, lease and payment
    modules.
-   An AI-assisted maintenance request classification flow.
-   Rules for maintenance priority, SLA deadlines, duplicate request
    checks and vendor matching.
-   Document text extraction and OCR-related processing paths.
-   A Streamlit dashboard with separate pages for the main operations
    modules.
-   n8n workflow JSON exports for key automation processes.
-   A local scheduler fallback for scheduled tasks.
-   Integration adapters and simulation paths for external services.
-   Sample data and sample documents for demonstration.
-   Project documentation, operating procedures and troubleshooting
    notes.
-   Automated tests for the implemented application paths.

The application has been run and checked locally. The dashboard pages
and several main user actions were manually checked during development.
The test suite was reported during development as passing 13 tests.
Please run the tests again on the current checkout before relying on
that result, as the result may change if the code or environment has
changed.

### What is not completed

The project has **not** been deployed to a public server or production
environment. It currently runs locally.

The following work is still required before production use:

-   Deploy the backend, dashboard and database to an agreed hosting
    environment.
-   Configure production secrets, HTTPS, access policies, backups and
    monitoring.
-   Connect and test the client's actual email, chat, spreadsheet and
    property-management systems.
-   Import the workflow JSON files into the client's n8n instance,
    configure credentials and run end-to-end tests.
-   Confirm the client's business rules, SLA definitions, notification
    templates and approval steps.
-   Test with approved real or client-provided data.
-   Verify role permissions and tenant-data separation for the intended
    production roles.
-   Measure human intervention time and operational KPIs using real
    workflow runs.

Some integrations and AI calls can run in a simulated or local mode when
credentials or external services are not configured. A successful local
demonstration does not mean those external integrations are live.

## 3. Main features

### 3.1 Maintenance management

The maintenance module supports the handling of maintenance requests.
The intended flow is:

1.  A maintenance request is submitted.
2.  The request is checked and processed by the backend.
3.  The AI-assisted flow can classify the request and return structured
    information.
4.  Safety and rule checks are applied.
5.  The decision logic assigns a priority and an SLA deadline.
6.  Duplicate-request checks can identify similar existing tickets.
7.  Vendor matching logic can help identify a suitable vendor.
8.  The request and related activity can be viewed through the
    dashboard.

The priority logic supports critical, high, medium and low categories.
The current implementation includes deterministic rules and a simulation
path so the flow can be demonstrated without a live AI service.

### 3.2 Tenant management

The tenant module provides a place to view and manage tenant records.
The backend includes tenant-related API routes and database models. The
dashboard includes a Tenant Management page for reviewing and managing
records.

### 3.3 Tenant onboarding

The onboarding module is intended to manage a tenant application and
onboarding process. It includes document-processing support and an
onboarding workflow export.

The document-processing code includes PDF text extraction and image OCR
paths. OCR depends on the relevant local software and packages being
installed. If those dependencies are unavailable, the application may
use a fallback or may not be able to process that document type.

### 3.4 Lease management

The lease module stores and manages lease-related information. It
supports the lease-management workflow and provides a dashboard page for
reviewing lease records and related activity.

### 3.5 Rent and payment follow-ups

The payment module provides payment-related records and dashboard views.
The lease and rent workflow export is intended to support scheduled rent
reminders and lease-related follow-ups.

Actual reminders depend on the scheduler and notification integration
being configured and running. A workflow export by itself does not send
live reminders.

### 3.6 Operations dashboard and analytics

The Streamlit dashboard brings the main application modules together.
The pages included in the current dashboard are:

-   Overview
-   Tenant Management
-   Maintenance Management
-   Tenant Onboarding
-   Lease Management
-   Payment Management
-   Analytics
-   Audit Logs
-   System Monitoring
-   Settings

The analytics module includes KPI calculations and reporting views. The
project is designed to track operational measures such as maintenance
volume, SLA status and workflow activity. Results shown with sample or
synthetic data are demonstration results, not measured results from a
live property operation.

### 3.7 Audit logs and system monitoring

The backend includes audit-log and system-related modules. These are
intended to help review application activity and basic system status.
Production monitoring, alerting, log retention and security controls
still need to be configured for the target hosting environment.

## 4. AI and automation components

### Maintenance classification flow

The maintenance triage flow is implemented using LangGraph. The reported
flow contains these stages:

-   `sanitize_input`
-   `ai_classify`
-   `safety_guard`

The AI client is designed to return structured output validated with
Pydantic. A deterministic simulation mode is also included for local
testing when a live model connection is not configured.

### Decision and matching logic

The application includes rule-based decision logic for:

-   Maintenance priority.
-   SLA deadline assignment.
-   Similar or duplicate maintenance request detection using RapidFuzz.
-   Vendor matching using multiple factors.

These components help structure the workflow. Their accuracy and
suitability should be evaluated against the client's actual property
operations and data before production use.

### Document processing

The document-processing components include:

-   PDF text extraction using available PDF libraries.
-   Image OCR using `pytesseract`, when Tesseract OCR is installed and
    configured.
-   Image handling using Pillow.

The supported file types and extraction quality depend on the installed
dependencies and the quality of the uploaded documents.

## 5. n8n workflows and scheduled tasks

The project includes three n8n workflow JSON exports:

-   `maintenance_workflow.json`
-   `onboarding_workflow.json`
-   `lease_rent_workflow.json`

They represent the maintenance, onboarding and lease/rent automation
flows.

These are workflow export files. To use them in a live environment, an
operator must import them into n8n, configure credentials and
environment-specific values, check every node, activate the workflows
and run test executions. The presence of the JSON files in the
repository does not mean that a live n8n instance is already connected
or running.

A local APScheduler-based fallback is also included through:

``` bash
python scripts/run_scheduler.py
```

Run scheduled jobs only after reviewing their configuration. Avoid
enabling live notifications until the correct recipients, credentials
and test data have been configured.

## 6. Integrations and simulation modes

The codebase includes adapters or configuration paths for the following
types of services:

-   OpenAI-compatible AI calls.
-   Gmail or SMTP email.
-   Slack notifications.
-   CSV and Excel files.
-   Google Sheets.
-   Generic property-management REST APIs.

The availability of an adapter does not mean that a live account is
connected. External services require valid credentials, permissions,
endpoint details and testing.

For a local review, use the configured simulation or sample-data mode
where available. Do not add private API keys, passwords or client
credentials to the repository.

## 7. Technology used

The main technologies used in the project include:

  Area                          Technology
  ----------------------------- --------------------------------------
  Backend API                   Python, FastAPI
  Dashboard                     Streamlit
  Database layer                SQLAlchemy
  Local database                SQLite
  Database migration            Alembic
  Production database support   PostgreSQL configuration
  AI workflow orchestration     LangGraph
  Structured validation         Pydantic
  Similarity matching           RapidFuzz
  Document processing           pypdf / PyMuPDF, Pillow, pytesseract
  Workflow automation           n8n
  Local scheduling              APScheduler
  Data handling                 Pandas
  Testing                       Pytest
  API documentation             FastAPI / Swagger UI

The exact packages and versions are defined by the dependency files in
the repository.

## 8. Sample data

The project includes synthetic sample data to make it possible to review
the dashboard and application flows without using private tenant or
property information.

The sample dataset was reported to include:

-   20 properties.
-   100 units.
-   100 tenants.
-   15 vendors.
-   100 maintenance tickets.
-   100 leases.
-   100 payment records.

Sample documents are also included under `documents/sample_documents/`.

These records are for demonstration and testing only. They are not real
client records and should not be interpreted as actual
property-operation results.

## 9. Project structure

The project is organised into backend services, dashboard pages,
workflow exports, scripts, data, documents and tests. The main folders
and files are expected to include items similar to the following:

``` text
AIPropertyManagement/
|
|-- backend/
|   |-- main.py
|   |-- API routes and schemas
|   |-- database models and configuration
|   |-- services
|   |-- AI and document-processing modules
|
|-- dashboard/
|   |-- app.py
|   |-- pages/
|
|-- n8n/
|   |-- maintenance_workflow.json
|   |-- onboarding_workflow.json
|   |-- lease_rent_workflow.json
|
|-- scripts/
|   |-- seed_database.py
|   |-- run_scheduler.py
|
|-- documents/
|   |-- sample_documents/
|
|-- tests/
|-- data/
|-- docs/
|-- requirements.txt
|-- .env.example
|-- README.md
```

This is a guide to the main project areas, not a guaranteed complete
file listing. The actual repository may contain additional modules and
supporting files. Please use the repository's current folder names if
they differ from this outline.

## 10. Download the project

You can download the source code in either of these ways.

### Option A: Download ZIP from GitHub

1.  Open the GitHub repository:\
    `https://github.com/KG1811/AIPropertyManagement-`
2.  Select the **Code** button.
3.  Select **Download ZIP**.
4.  Extract the ZIP file to a folder on your computer.
5.  Open a terminal or PowerShell window in the extracted project
    folder.

### Option B: Clone using Git

Install Git first, then run:

``` bash
git clone https://github.com/KG1811/AIPropertyManagement-.git
cd AIPropertyManagement-
```

If the repository URL or default branch changes, use the current clone
URL shown on the GitHub repository page.

## 11. Local setup

The instructions below are for Windows PowerShell. They assume Python is
installed and available from the terminal.

### Step 1: Create a virtual environment

``` powershell
python -m venv .venv
```

### Step 2: Activate it

``` powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks script activation, use Command Prompt instead:

``` bat
.venv\Scripts\activate.bat
```

### Step 3: Install dependencies

``` powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If a dependency fails to install, check the Python version and the
package requirements listed in the repository. Do not assume that every
optional integration or OCR dependency is installed automatically.

### Step 4: Configure environment variables

If the repository contains `.env.example`, make a local copy:

``` powershell
Copy-Item .env.example .env
```

Open `.env` and review the settings. Add credentials only if you intend
to test a real external integration. For a basic local review, keep the
available local or simulation settings.

**Do not commit `.env` or any file containing passwords, API keys,
tokens or private data to GitHub.**

### Step 5: Initialise the database

If the repository contains the Alembic configuration and migration
files, run:

``` powershell
python -m alembic upgrade head
```

If the project requires sample data, run the seed script:

``` powershell
python scripts/seed_database.py
```

The seed script may create or reset demonstration records. Review the
script before running it against any database containing information you
need to keep.

## 12. Run the application

Open two terminal windows in the project folder. Activate the virtual
environment in both.

### Terminal 1: Start the backend

``` powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

The backend should be available at:

-   API base: `http://127.0.0.1:8000`
-   Health check: `http://127.0.0.1:8000/health`
-   Interactive API documentation: `http://127.0.0.1:8000/docs`

The root URL may return a 404 response because the application uses
specific API routes. Use `/health` to check the backend status.

### Terminal 2: Start the dashboard

``` powershell
python -m streamlit run dashboard/app.py --server.port 8501
```

Open the dashboard in your browser:

`http://localhost:8501`

Keep both terminal windows running while using the application. Stop a
running service with `Ctrl + C` in its terminal.

If a command or path differs in the checked-out version, inspect the
repository structure and use the actual module or script path provided
there.

## 13. How to check the project

A reviewer can use the following steps to explore the local application.

1.  Download the repository and follow the setup instructions.
2.  Start the backend and dashboard.
3.  Open the dashboard at `http://localhost:8501`.
4.  Sign in using the local development credentials supplied in the
    repository's setup instructions, if authentication is enabled.
5.  Open the Overview page and review the sample operational data.
6.  Open Tenant Management and review the sample tenant records. If the
    interface supports it, create a test tenant using clearly fictional
    details.
7.  Open Maintenance Management and submit a test maintenance request.
    Use a fictional issue and check how the request is displayed and
    classified.
8.  Open Tenant Onboarding and review the sample onboarding records and
    document-processing flow.
9.  Open Lease Management and review the sample lease records.
10. Open Payment Management and review the sample payment records and
    related status information.
11. Open Analytics and review the available KPI and reporting views.
12. Open Audit Logs and System Monitoring to inspect the available
    activity and system information.
13. Open Settings to review the configuration options.
14. Open `http://127.0.0.1:8000/docs` to inspect the API routes and try
    suitable endpoints using test data.

Use only fictional test information during a public review. Do not
upload real identity documents, bank details, tenant records or other
personal information to this local demo.

### Login information

Use only credentials documented in the repository's current local setup
instructions or supplied separately by the project owner. Do not assume
that example manager, staff or tenant accounts exist unless they are
explicitly listed and tested in the current version.

## 14. API modules

The backend includes versioned API areas for the main application
modules. The implemented route groups include:

-   Authentication
-   Tenants
-   Properties
-   Maintenance
-   Onboarding
-   Leases
-   Payments
-   Analytics
-   Audit logs
-   System information

The exact endpoints, request fields and response formats can be reviewed
in the automatically generated Swagger documentation at:

`http://127.0.0.1:8000/docs`

This documentation is available while the local backend is running.

## 15. Run the tests

The project includes automated tests. From the project root, activate
the virtual environment and run:

``` powershell
python -m pytest -v
```

The development test run was reported as 13 passed and 0 failed after a
login-validation fix. This is a previously reported development result,
not a guarantee that the tests will pass on every computer. Run the
command above in the current environment to see the actual result.

If tests fail, check the error output, Python version, installed
dependencies, environment variables and database configuration.

## 16. KPI and performance measures

The analytics and workflow components are intended to help report
operational measures such as:

-   Number of maintenance requests.
-   Maintenance request priority and status.
-   SLA deadlines and adherence.
-   Lease and rent follow-up activity.
-   Tenant onboarding progress.
-   Workflow and audit activity.

The project is designed to support reporting on manual effort and
operational performance. However, the project has not yet been used in a
live property operation to establish verified time savings, error-rate
reductions or SLA improvements. These figures must be measured using
agreed definitions and actual workflow data.

In particular, the target of less than two minutes of human intervention
per maintenance ticket has not been independently measured or
established by the local demo.

## 17. Live services versus local demonstration

  -----------------------------------------------------------------------
  Component                           Current review status
  ----------------------------------- -----------------------------------
  FastAPI backend                     Runs locally

  Streamlit dashboard                 Runs locally

  SQLite database                     Used for local development

  PostgreSQL                          Configuration/support included;
                                      production deployment not completed

  AI maintenance classification       Structured AI path and local
                                      simulation path included; live use
                                      requires credentials and
                                      configuration

  n8n workflows                       JSON exports included; import,
                                      credential setup and live execution
                                      still required

  Email                               Adapter/configuration path
                                      included; live sending requires an
                                      email account and credentials

  Slack                               Adapter/configuration path
                                      included; live notifications
                                      require workspace credentials

  Google Sheets                       Integration path included; live
                                      access requires account/API
                                      configuration

  External PMS                        Generic API integration path
                                      included; client-specific API
                                      integration and testing still
                                      required

  OCR                                 Depends on the relevant OCR
                                      software and packages being
                                      installed

  Public hosting                      Not deployed

  Production data                     Not connected; sample data is
                                      synthetic
  -----------------------------------------------------------------------

## 18. Security and production considerations

This repository is a local MVP and should be reviewed before any
production use.

Before deployment, the project will need, at minimum:

-   Production-grade secret management.
-   HTTPS and secure deployment configuration.
-   Strong password and session policies.
-   Review and testing of role-based access permissions.
-   Tenant and property data access separation.
-   Database backups and recovery procedures.
-   Input validation and file-upload security checks.
-   Logging, monitoring and alerting.
-   Rate limiting and other API protections where appropriate.
-   Dependency and vulnerability review.
-   Testing with the client's actual workflow rules and approved data.
-   A documented deployment and rollback process.

The local development login and sample data are for evaluation only.
Change any development credentials before exposing an instance to a
network.

## 19. Documentation and handover material

The repository also contains supporting project material, including
architecture and process documentation, deployment guidance, operating
procedures, troubleshooting information and a demo walkthrough script,
where present.

These documents are intended to help another developer or operations
team understand the application and continue the setup. Review the
current `docs/` folder for the exact documents included in the
repository.

## 20. Demo video

The recorded walkthrough is available here:

**[Watch the AI PropertyOps project
demo](https://youtu.be/Z7iBt2hCfZo)**

The video demonstrates the application as it was running locally during
recording. It should be viewed together with the setup instructions in
this README. The video is not evidence of a public deployment or live
connection to external client systems.

## 21. Next steps

The next phase is to move from the local MVP to a client-configured and
deployed application. This will require access to the client's hosting
environment, approved property data, API documentation, integration
credentials and confirmed business processes.

The remaining work includes configuring the live integrations, importing
and testing the n8n workflows, validating permissions and data handling,
deploying the application, and measuring the agreed operational KPIs
using real workflow runs.

------------------------------------------------------------------------

## Project information

**Project:** AI PropertyOps Automation Platform\
**Developer:** Khushi Gaba\
**GitHub repository:** https://github.com/KG1811/AIPropertyManagement-\
**Demo video:** https://youtu.be/Z7iBt2hCfZo\
**Current status:** Local MVP; not deployed to production
