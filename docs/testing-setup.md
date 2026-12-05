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
## FR-02: Login and Logout Testing

### Implemented Functionality

- Student and administrator authentication.
- Secure password hash verification.
- Generic error messages for invalid credentials.
- Authenticated session creation.
- Role-specific dashboard redirection.
- Protected dashboard routes.
- POST-based logout with CSRF protection.
- Session clearing after logout.
- Authentication-aware home page navigation.
- CSRF token regeneration after successful login.

### Automated Test Files

| Test File | Tests | Passed | Failed |
|---|---:|---:|---:|
| test_database.py | 2 | 2 | 0 |
| test_home.py | 2 | 2 | 0 |
| test_registration.py | 11 | 11 | 0 |
| test_registration_integration.py | 5 | 5 | 0 |
| test_user_repository.py | 2 | 2 | 0 |
| test_login.py | 12 | 12 | 0 |
| test_login_integration.py | 23 | 23 | 0 |
| **Total** | **57** | **57** | **0** |

### Test Execution Results

- Test date: December 5, 2026.
- Python version: 3.14.2.
- pytest version: 9.2.0.
- pytest-flask version: 1.3.0.
- Operating system: Windows.
- Execution time: 4.54 seconds.
- Pass rate: 100%.
- Test database: academic_planner_test.
- Implementation commit: a52b867.

### Manual Browser Testing

| Test Scenario | Result |
|---|---|
| Student login | Passed |
| Student dashboard redirection | Passed |
| Student logout | Passed |
| Administrator login | Passed |
| Administrator dashboard redirection | Passed |
| Administrator logout | Passed |
| Protected dashboard access after logout | Passed |
| Invalid credentials rejection | Passed |
| Registration page regression check | Passed |

### Issue Identified and Resolved

During integration testing, four logout-related tests initially failed because the CSRF session token was missing after successful authentication.

The authentication controller was updated to remove cached CSRF token information and generate a fresh token after clearing the previous session.

Following the correction, all 57 automated tests passed. CSRF protection remained enabled.

### Current Limitations

- Login rate limiting is not implemented.
- Production HTTPS configuration is not implemented.
- Server-side session revocation is not implemented.
- The student and administrator dashboards currently provide initial role-specific landing pages.
- Additional role-based access control verification will be completed under FR-03.

### Conclusion

FR-02 has been implemented and verified for the current Phase 4 development scope. All existing FR-01 and foundation tests continue to pass without regression.