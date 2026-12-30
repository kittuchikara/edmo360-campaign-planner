# EDMO 360 Campaign Planner

An offline-first, human-in-the-loop university marketing
campaign planner built for the fictional Connected University.

The application converts an event brief into campaign
recommendations, generates marketing assets, performs
policy checks, supports human approval, and simulates
campaign launches.

## Demo Login Credentials

| Role       | Email                  | Password       |
|---         |---                     |---             |
| Marketing  | marketing@example.edu  | Marketing@123  |
| Admissions | admissions@example.edu | Admissions@123 |

- Marketing: Full access to the campaign planner.
- Admissions: Authentication allowed, but planner access denied.

These accounts are provided for demonstration purposes only.
All campaign data is fictional and launches are simulated.

## Features

- JWT-based authentication
- Role-based access control
- Event brief creation
- Contextual campaign recommendations
- Editable budgets and registration estimates
- Offline template-based content generation
- Advertisement, landing page and registration form generation
- Policy validation
- Human-in-the-loop asset approval
- Approval reset after editing or regeneration
- Simulated campaign launch
- Database-backed audit logging
- Streamlit dashboard
- Automated backend testing

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | Streamlit |
| Backend | FastAPI |
| Language | Python |
| Database | MySQL |
| ORM | SQLAlchemy |
| Schema validation | Pydantic |
| Authentication | JWT |
| Password hashing | pwdlib |
| API testing | Swagger UI |
| Automated testing | pytest and FastAPI TestClient |
| Content generation | Offline Python templates |

## Architecture

```text
Marketing User
      |
      v
Streamlit Frontend
      |
      | REST API + JWT
      v
FastAPI Backend
      |
      +-- Authentication and Authorization
      |
      +-- Campaign Recommendation Engine
      |
      +-- Text Generator Interface
      |       |
      |       +-- Offline Template Generator
      |
      +-- Policy Validators
      |
      +-- Human Approval Service
      |
      +-- Simulated Launch Service
      |
      +-- Audit Logging
      |
      v
SQLAlchemy ORM
      |
      v
MySQL Database
```

The frontend communicates with the backend through REST APIs.

MySQL is the persistent source of truth. Streamlit session
state is used for authentication and UI navigation rather
than permanent campaign storage.

Authorization, policy checks, and approval gates are
enforced by the backend.

## User Roles

| Permission | Marketing | Admissions |
|---|---|---|
| Authenticate | Yes | Yes |
| Access campaign planner | Yes | No |
| Create campaign | Yes | No |
| Generate recommendations | Yes | No |
| Edit budget | Yes | No |
| Approve plan | Yes | No |
| Generate assets | Yes | No |
| Edit assets | Yes | No |
| Approve assets | Yes | No |
| Launch campaign | Yes | No |
| Access audit history | Yes | No |

Admissions users receive HTTP 403 for protected planner APIs.

## Campaign Workflow

```text
DRAFT
  |
  v
RECOMMENDED
  |
  v
PLAN_APPROVED
  |
  v
ASSETS_PENDING
  |
  v
READY_TO_LAUNCH
  |
  v
LAUNCHED
```

An approved asset returns to DRAFT when edited or regenerated.

If a required asset loses approval, the campaign returns
from READY_TO_LAUNCH to ASSETS_PENDING.

A launched campaign cannot be launched again.

## Recommendation Engine

The recommendation engine generates five campaign channels
using the event brief and contextual budget allocation.

| Channel | Assumed cost per registration |
|---|---:|
| Meta Ads | $15 |
| LinkedIn Ads | $30 |
| Google Search | $20 |
| Retargeting | $10 |
| Email | $5 |

Estimated registrations are calculated as:

```python
estimated_registrations = int(
    budget / cost_per_registration
)
```

The displayed costs are illustrative assumptions for this
prototype, not verified advertising industry benchmarks.

Marketing users can edit budgets and select channels before
approving the plan.

The selected budget must not exceed the campaign's total
budget.

## Text Generation

Content generation is implemented behind a common
TextGenerator interface.

The supported generation methods are:

- generate_ad()
- generate_landing_page()
- generate_registration_form()

The TemplateGenerator implementation works completely
offline using predefined templates and campaign-specific
information.

Each selected channel receives one advertisement.

The generator also creates:

- One landing page.
- One registration form.

An external LLM provider is not required for the current
prototype. An optional LLM implementation can be added
through the same interface in the future.

## Policy Checks

The backend checks generated and edited content for:

1. Google Search headlines exceeding 30 characters.
2. Google Search descriptions exceeding 90 characters.
3. Configured prohibited promises, including guaranteed
   admission, guaranteed employment and 100% placement.
4. Missing email-consent checkbox in registration forms.

Invalid edits are rejected by the backend.

Assets are revalidated before human approval and before
campaign launch.

Regex-based policy validation is a practical starting point
but cannot detect every misleading claim, paraphrase or
context-dependent promise.

## Human-in-the-Loop Approval

Generated assets begin in DRAFT status.

A Marketing user must review and approve each asset.

Editing or regenerating an asset:

- Resets its status to DRAFT.
- Removes the previous approver.
- Removes the previous approval timestamp.
- Requires another human approval.
- Recalculates the campaign lifecycle status.

Approved plans are locked against further budget and
channel modification for this prototype.

## Simulated Launch

A campaign can launch only when:

- The authenticated user has the Marketing role.
- The campaign plan is approved.
- All required assets exist.
- All required assets are approved.
- Policy checks pass.
- The selected budget is within the allowed limit.
- The user explicitly confirms the launch.
- The campaign has not already launched.

Launch is simulated.

No real advertisements are published, no emails are sent,
and no advertising money is spent.

## Data Model

### Users

Stores application users and their authentication details.

- id
- email
- password_hash
- role

### Campaigns

Stores event briefs and campaign lifecycle information.

- id
- event_type
- program
- event_title
- event_date
- event_time
- audience
- registration_goal
- paid_budget
- status
- created_by
- created_at
- launched_by
- launched_at

### Recommendations

Stores recommended channels and budget allocations.

- id
- campaign_id
- channel
- budget
- cost_per_registration
- estimated_registrations
- audience
- reason
- selected

### Assets

Stores generated marketing content as JSON.

- id
- campaign_id
- asset_type
- channel
- content
- status
- created_at
- approved_by
- approved_at

### Policy Checks

Stores content validation results.

- id
- asset_id
- passed
- errors
- checked_at

### Audit Logs

Stores campaign activity history.

- id
- user_id
- campaign_id
- action
- details
- created_at

### Relationships

```text
Users
  |
  +--< Campaigns
          |
          +--< Recommendations
          |
          +--< Assets
          |       |
          |       +--< Policy Checks
          |
          +--< Audit Logs
```

Audit events are stored in the same database transaction
as the corresponding successful mutations.

## Project Structure

```text
edmo360-campaign-planner/
|
|-- backend/
|   |-- __init__.py
|   |-- config.py
|   |-- main.py
|   |-- database.py
|   |-- models.py
|   |-- schemas.py
|   |-- security.py
|   |-- dependencies.py
|   |-- seed.py
|   |
|   |-- routers/
|   |   |-- __init__.py
|   |   |-- auth_routes.py
|   |   |-- campaign_routes.py
|   |   |-- recommendations.py
|   |   |-- assets.py
|   |
|   |-- services/
|   |   |-- __init__.py
|   |   |-- recommendations.py
|   |   |-- validators.py
|   |   |-- approvals.py
|   |   |-- audit.py
|   |
|   |-- generators/
|       |-- __init__.py
|       |-- base.py
|       |-- template.py
|
|-- frontend/
|   |-- app.py
|
|-- tests/
|   |-- test_campaign_planner.py
|
|-- .env.example
|-- .gitignore
|-- requirements.txt
|-- README.md
```

## Local Setup

### Prerequisites

- Python
- MySQL Server
- MySQL Workbench or MySQL command-line client
- Git

The application was tested using Python 3.13.1.

### Database Setup

Create a dedicated MySQL database and application user.

```sql
CREATE DATABASE IF NOT EXISTS edmo360;

CREATE USER IF NOT EXISTS 'edmo_user'@'localhost'
IDENTIFIED BY 'YOUR_DATABASE_PASSWORD';

GRANT ALL PRIVILEGES ON edmo360.*
TO 'edmo_user'@'localhost';
```

Replace YOUR_DATABASE_PASSWORD with your chosen local
database password.

Create a local .env file using .env.example and configure
the database connection and a unique JWT secret.

Never commit the actual .env file.

### Installation and Startup

After cloning the repository and configuring MySQL and .env,
open a terminal in the project root.

The following five commands are for Windows:

```cmd
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m backend.seed
.venv\Scripts\python -m uvicorn backend.main:app --reload
.venv\Scripts\python -m streamlit run frontend/app.py
```

Run the final Streamlit command in a separate terminal
while the FastAPI server remains running.

### Application URLs

Frontend:

http://localhost:8501

Backend:

http://127.0.0.1:8000

Interactive Swagger API documentation:

http://127.0.0.1:8000/docs

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /auth/login | Authenticate user |
| POST | /campaigns | Create campaign |
| GET | /campaigns | List campaigns |
| GET | /campaigns/{id} | Retrieve campaign |
| POST | /campaigns/{id}/recommendations | Generate recommendations |
| GET | /campaigns/{id}/recommendations | View recommendations |
| PATCH | /recommendations/{id} | Update channel |
| POST | /campaigns/{id}/approve-plan | Approve plan |
| POST | /campaigns/{id}/assets/generate | Generate assets |
| GET | /campaigns/{id}/assets | View assets |
| PATCH | /assets/{id} | Edit asset |
| POST | /assets/{id}/regenerate | Regenerate asset |
| POST | /assets/{id}/validate | Validate asset |
| POST | /campaigns/{id}/validate-assets | Validate all assets |
| POST | /assets/{id}/approve | Approve asset |
| GET | /assets/{id}/policy-checks | View validation history |
| POST | /campaigns/{id}/launch | Simulated launch |
| GET | /campaigns/{id}/audit | View audit logs |

## Automated Testing

The project includes 12 automated backend tests.

| Test | Result |
|---|---|
| Marketing user can access planner | PASS |
| Admissions receives 403 | PASS |
| Unauthenticated user rejected | PASS |
| Google headline limit enforced | PASS |
| Google description limit enforced | PASS |
| Guaranteed admission rejected | PASS |
| Guaranteed employment rejected | PASS |
| Missing email consent blocks approval | PASS |
| Asset generation before plan approval blocked | PASS |
| Editing approved asset resets approval | PASS |
| Launch with pending assets blocked | PASS |
| Confirmed launch succeeds | PASS |

Test execution result:

```text
12 passed, 1 warning in 10.72s
```

The warning relates to a TestClient dependency deprecation
and does not represent a test failure.

Testing also checks explicit launch confirmation,
launch auditing and duplicate-launch prevention.

### Running Tests

Create a separate test database and dedicated test user:

```sql
CREATE DATABASE IF NOT EXISTS edmo360_test;

CREATE USER IF NOT EXISTS 'edmo_test_user'@'localhost'
IDENTIFIED BY 'YOUR_TEST_DATABASE_PASSWORD';

GRANT ALL PRIVILEGES ON edmo360_test.*
TO 'edmo_test_user'@'localhost';
```

Set the dedicated testing connection in Command Prompt:

```cmd
set "TEST_DATABASE_URL=mysql+pymysql://edmo_test_user:YOUR_TEST_DATABASE_PASSWORD@localhost:3306/edmo360_test"
```

Run:

```cmd
python -m pytest tests/test_campaign_planner.py -v
```

Tests create and remove tables only in the dedicated
test database.

Never point automated tests at a production database.

## Key Design Decisions

### FastAPI and Streamlit

FastAPI provides a structured Python backend,
request validation and interactive API documentation.

Streamlit enables rapid frontend development using
the same programming language.

### MySQL Persistence

Campaigns, assets, recommendations, users and audit
events are stored persistently in a relational database.

### Offline-First Generation

Template generation avoids external API costs,
network dependencies and mandatory provider keys.

### Human Approval

Generated content cannot be launched without explicit
human approval, reducing the risk of publishing
unverified or misleading marketing material.

### Server-Side Enforcement

Role restrictions, validations and approval gates
are implemented in the backend so that bypassing
the frontend does not bypass business rules.

### Simulated Launch

Actual advertising integrations are excluded to
keep the prototype safe, reproducible and free
from real advertising expenditure.

## AI Coding Tool Disclosure

ChatGPT was used during development for project planning,
code scaffolding, debugging, reviewing implementation
logic, and creating automated tests and documentation.

The application was developed incrementally, with
manual verification through Swagger UI and Streamlit,
followed by automated backend testing.

## Live Demo

- Live Application: https://respectful-spontaneity-production-e5a45430.up.railway.app/
- Backend API Documentation: https://edmo360-campaign-planner-production.up.railway.app/docs

## Deployment

The application is deployed on Railway using three services:

- Streamlit frontend
- FastAPI backend
- Persistent MySQL database

The deployed application supports the complete campaign
planning workflow, authentication, human approval,
policy validation and simulated launch.