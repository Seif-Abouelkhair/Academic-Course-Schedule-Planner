# Testing Environment Setup

## Academic Course & Schedule Planner
CSAI 203 - Fall 2026

## 1. Testing Tools

- pytest
- pytest-flask
- unittest.mock
- MySQL
- Flask Test Client

## 2. Install Dependencies

Activate the Python virtual environment and run:

```powershell
python -m pip install -r requirements.txt
```

## 3. Prepare the Test Database

Generate temporary copies of the schema and seed scripts:

```powershell
(Get-Content database/schema.sql -Raw).Replace('academic_planner', 'academic_planner_test') | Set-Content -Encoding utf8 "$env:TEMP\planner_test_schema.sql"

(Get-Content database/seed.sql -Raw).Replace('academic_planner', 'academic_planner_test') | Set-Content -Encoding utf8 "$env:TEMP\planner_test_seed.sql"
```

Import the temporary scripts using MySQL:

```powershell
$mysql = "C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe"

$schemaPath = "$env:TEMP\planner_test_schema.sql".Replace('\', '/')

& $mysql -u root -p --execute="SOURCE $schemaPath"

$seedPath = "$env:TEMP\planner_test_seed.sql".Replace('\', '/')

& $mysql -u root -p --execute="SOURCE $seedPath"
```

Import the seed data only once into a fresh test database.

Adjust the MySQL executable path if necessary.

## 4. Create a Test Database User

Connect to MySQL as root and execute:

```sql
CREATE USER 'planner_test_user'@'localhost'
IDENTIFIED BY 'YOUR_TEST_PASSWORD';

GRANT SELECT, INSERT, UPDATE, DELETE
ON academic_planner_test.*
TO 'planner_test_user'@'localhost';
```

Choose a private password for the test database user.

## 5. Configure Environment Variables

Copy the example configuration:

```powershell
Copy-Item .env.test.example .env.test
```

Update DB_PASSWORD in .env.test with the password
created in the previous step.

Never commit .env or .env.test to GitHub.

## 6. Run Automated Tests

Run the complete test suite:

```powershell
python -m pytest -v
```

Run registration unit tests:

```powershell
python -m pytest tests/test_registration.py -v
```

Run registration integration tests:

```powershell
python -m pytest tests/test_registration_integration.py -v
```

Run repository transaction tests:

```powershell
python -m pytest tests/test_user_repository.py -v
```

## 7. Database Isolation

Development database: academic_planner

Testing database: academic_planner_test

Development user: planner_user

Testing user: planner_test_user

The pytest configuration validates the test database
name and username before creating the Flask application.

Registration integration tests create temporary accounts
and remove them after execution.

## 8. FR-01 Testing Results

| Test Category | Passed |
|---|---:|
| Home and session configuration | 2 |
| Database connection and isolation | 2 |
| Registration unit tests | 11 |
| Registration integration tests | 5 |
| Repository transaction tests | 2 |
| Total | 22 |

All 22 tests passed on December 5, 2026.

Execution time: 1.31 seconds.

## 9. Testing Limitations

- University email domain validation does not verify
  ownership of the email address.
- Repository commit and rollback behavior is tested
  using mocked database connections.
- Integration tests require a configured MySQL test
  database.
- Test execution time may vary across computers.