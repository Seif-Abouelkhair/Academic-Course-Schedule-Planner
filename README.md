# Academic Course & Schedule Planner

A web-based academic planning application developed for **CSAI 203 – Introduction to Software Engineering, Fall 2026**, at Zewail City of Science, Technology and Innovation.

The application helps students explore courses, review prerequisites, organize semester plans, and monitor academic progress. It also provides administrative functionality for managing academic information.

## Project Information

- **Course:** CSAI 203 – Introduction to Software Engineering
- **Semester:** Fall 2026
- **Architecture:** Model–View–Controller (MVC)
- **Backend:** Python and Flask
- **Database:** MySQL
- **Frontend:** HTML, CSS, JavaScript, and Jinja2
- **Repository:** https://github.com/Seif-Abouelkhair/Academic-Course-Schedule-Planner

## Team Members

| Name | Student ID |
|---|---|
| Seif Ahmed Abouelkhair | 202401936 |
| Mohab Mohamed | 202401064 |
| Eyad Mohamed | 202402463 |

## Main Features

The project is designed to support the following academic workflows:

- User authentication and role-based access.
- Course catalog browsing and prerequisite information.
- Academic records and completed-course tracking.
- Semester planning and course selection.
- Schedule conflict validation.
- GPA estimation and academic progress monitoring.
- Administrative management of academic information.

**Implementation status:** The Phase 4 implementation report documents 12 of the 22 functional requirements as implemented (54.55%). Features beyond that baseline should not be considered fully implemented unless verified in the current source code.

## Project Architecture

The application follows the MVC architecture:

- **Models:** Represent application data and database-related operations.
- **Views:** Render the user interface using HTML and Jinja2 templates.
- **Controllers:** Handle incoming requests, coordinate application logic, and return responses.
- **Services and repositories:** Separate business rules from database access.

The application uses Flask Blueprints to organize its main modules.

## Project Structure

```text
Academic-Course-Schedule-Planner/
│
├── .github/
│   └── workflows/
│       └── ci.yml
│
├── database/
│   ├── schema.sql
│   ├── seed.sql
│   └── migrations/
│
├── deployment/
│   ├── README.md
│   └── docker-compose.yml
│
├── docs/
│   ├── Phase_4_Implementation_Report.docx
│   ├── SDD.pdf
│   ├── SRS.docx
│   ├── README.md
│   └── testing-setup.md
│
├── src/
│   └── app/
│       ├── controllers/
│       ├── models/
│       ├── services/
│       ├── templates/
│       ├── static/
│       ├── database.py
│       └── __init__.py
│
├── tests/
│
├── .dockerignore
├── .env.example
├── .env.test.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## Local Development Setup

### 1. Clone the repository

```bash
git clone https://github.com/Seif-Abouelkhair/Academic-Course-Schedule-Planner.git
cd Academic-Course-Schedule-Planner
```

### 2. Create and activate a virtual environment

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### 4. Configure environment variables

Create your local `.env` file using `.env.example` as a template.

Set the database connection details and a secure Flask `SECRET_KEY`.

Do not commit `.env` or share it in the submission archive.

### 5. Configure MySQL

Create the application database and database user, then execute:

```sql
SOURCE database/schema.sql;
SOURCE database/seed.sql;
```

Import the seed data only when initializing a fresh database.

### 6. Run the application

```powershell
flask --app src.app:create_app run
```

Open:

http://127.0.0.1:5000

## Running Tests

The automated test suite uses `pytest` and requires a separate test database.

1. Configure MySQL with the test database and restricted test user.
2. Create `.env.test` using `.env.test.example`.
3. Follow the detailed instructions in `docs/testing-setup.md`.

Run the tests:

```powershell
python -m pytest -q
```

The Phase 4 report records 426 passing tests on its documented submission baseline. Check the current test run or CI result for the latest count.

## Docker Deployment

The project includes a Dockerfile and Docker Compose configuration for running the Flask application with MySQL.

Follow the instructions in:

`deployment/README.md`

The provided Flask command uses the development server and is intended for demonstration and development, not production deployment.

## Continuous Integration

GitHub Actions is configured under:

`.github/workflows/ci.yml`

The workflow provides automated checks when changes are pushed to the configured branches and when pull requests are created.

Check the repository's **Actions** tab for the latest workflow results.

## Documentation

Additional project documentation is available in the `docs/` directory:

- Software Requirements Specification (SRS).
- Software Design Description (SDD).
- Phase 4 Implementation and Testing Report.
- Testing environment setup and module guides.

## Security Notes

- Keep local environment files and credentials private.
- Use the provided example environment files for configuration.
- The application includes CSRF protection and password hashing.
- Database access should use the configured application and test users with appropriate permissions.

## Project Status

The project has progressed through implementation, testing, CI configuration, and Docker deployment preparation.

The final submission should be evaluated against the actual implemented requirements, test evidence, and documented limitations rather than planned features alone.
