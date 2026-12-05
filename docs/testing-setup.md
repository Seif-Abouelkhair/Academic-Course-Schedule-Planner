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
## FR-03: Role-Based Access Control Testing

### Implemented Functionality

- Student and administrator role verification.
- Database-backed authorization.
- Student and administrator identity retrieval.
- Authentication-required decorator.
- Role-required decorator.
- Request-scoped authenticated identity.
- Student ownership verification helper.
- Rejection of nonexistent accounts.
- Rejection of unsupported roles.
- Rejection of missing role-specific records.
- Prevention of unauthorized cross-role access.
- Custom HTTP 403 Access Denied page.
- Dynamic response cache protection.

### Automated Test Results

| Test File | Tests | Passed | Failed |
|---|---:|---:|---:|
| test_database.py | 2 | 2 | 0 |
| test_home.py | 2 | 2 | 0 |
| test_registration.py | 11 | 11 | 0 |
| test_registration_integration.py | 5 | 5 | 0 |
| test_user_repository.py | 2 | 2 | 0 |
| test_login.py | 12 | 12 | 0 |
| test_login_integration.py | 23 | 23 | 0 |
| test_rbac.py | 21 | 21 | 0 |
| test_rbac_integration.py | 20 | 20 | 0 |
| **Total** | **98** | **98** | **0** |

### Testing Environment

- Test date: December 5, 2026.
- Python version: 3.14.2.
- pytest version: 9.2.0.
- pytest-flask version: 1.3.0.
- Operating system: Windows.
- Test database: academic_planner_test.
- Pass rate: 100%.

### Unit Testing

The 21 RBAC unit tests verify authentication decorators, role validation, database role precedence, request identity, invalid accounts, missing role-specific records, and student ownership verification.

Database access is mocked to isolate authorization logic.

### Integration Testing

The 20 RBAC integration tests verify repository identity lookup, authenticated sessions, cross-role access prevention, custom error responses, student ownership checks, and cache-control headers.

Ownership verification uses test-only routes to validate the shared authorization mechanism without exposing additional production routes.

### Manual Browser Testing

| Test Scenario | Result |
|---|---|
| Guest access to student dashboard | Passed |
| Guest access to administrator dashboard | Passed |
| Student access to student dashboard | Passed |
| Administrator access to administrator dashboard | Passed |
| Student access to restricted administrator dashboard | Passed |
| Administrator access to restricted student dashboard | Passed |
| Custom 403 error page | Passed |
| Role-specific return navigation | Passed |
| Logout and protected page access | Passed |
| Browser history and protected page refresh | Passed |
| Dynamic response cache headers | Passed |
| Static resource cache policy | Passed |

### Issue Identified and Resolved

During browser verification, Flask initially displayed its default Forbidden page instead of the custom Access Denied template.

After troubleshooting and refreshing the running application, the custom error page displayed correctly.

The precise underlying cause was not independently established.

### Current Limitations

- Ownership tests currently verify the reusable authorization mechanism through test-only routes.
- Actual academic record and semester plan ownership enforcement must be tested when the corresponding features are implemented.
- Future protected controllers must explicitly apply the authorization decorators.
- Cache-control headers do not replace server-side authorization.
- Production security enhancements remain outside the current implementation scope.

### Conclusion

The shared FR-03 authorization mechanism has been implemented and verified for the current application scope.

All 41 new RBAC tests and all 57 previous tests pass successfully without regression.

The authorization guide provides implementation rules for integrating subsequent functional requirements.
## FR-08 — Maintain Completed Courses Testing

### Automated Unit Testing

| Test File | Passed Tests |
|---|---:|
| test_completed_course.py | 7 |
| test_completed_course_repository.py | 29 |
| test_gpa_service.py | 19 |
| test_progress_service.py | 25 |
| test_academic_record_service.py | 42 |
| Total | 122 |

### Automated Integration Testing

The file tests/test_completed_course_integration.py contains 49 integration tests covering:

- Academic record page accessibility.
- Academic summary calculations.
- Student dashboard navigation.
- Academic record creation, modification and deletion.
- Failed and repeated course attempts.
- Duplicate record prevention.
- Invalid input rejection.
- Automatic earned credit calculations.
- Manipulated form data rejection.
- Student ownership enforcement.
- Unauthorized administrator and guest access.
- CSRF protection.
- Database integrity constraints.
- Cross-student repository operations.
- HTTP cache-control behavior.

### Integration Testing Issue and Resolution

During the initial integration test execution, 42 tests passed and 7 failed.

The failed tests involved temporary academic records created after student authentication.

The observed behavior was consistent with pytest-flask maintaining a persistent application context while MySQL retained an earlier transaction snapshot.

Consequently, some newly inserted temporary records were not visible to subsequent application requests.

This caused unexpected HTTP 404 responses during record modification and deletion, as well as a duplicate attempt being rejected by the database rather than the initial service validation.

The issue was resolved by overriding the pytest-flask _push_request_context fixture in tests/conftest.py.

This allows individual test-client requests to manage their application contexts and database connections more closely to normal Flask request execution.

No application controllers, repositories, business rules or test assertions were weakened or modified to resolve these failures.

After applying the fixture correction:

- All 49 FR-08 integration tests passed.
- All 122 FR-08 unit tests passed.
- All 98 previous tests passed.

### Manual Testing

| Scenario | Result |
|---|---|
| View academic records | Passed |
| Add completed course | Passed |
| Record persistence after refresh | Passed |
| Duplicate attempt prevention | Passed |
| Edit academic record | Passed |
| Failed course credit calculation | Passed |
| Repeated course credit calculation | Passed |
| Cancel record deletion | Passed |
| Confirm record deletion | Passed |
| Automatic GPA recalculation | Passed |
| Automatic credit progress recalculation | Passed |
| Student ownership enforcement | Passed |
| Unauthorized administrator access | Passed |
| Unauthenticated access | Passed |
| CSRF protection | Passed |

### Final Regression Results

| Component | Passed | Failed |
|---|---:|---:|
| Previous tests | 98 | 0 |
| FR-08 unit tests | 122 | 0 |
| FR-08 integration tests | 49 | 0 |
| Total | 269 | 0 |

Overall test pass rate: 100%.

FR-08 contributed 171 new automated tests.

### Database Isolation and Cleanup

Automated integration tests use the isolated academic_planner_test database and the restricted planner_test_user account.

The development database is academic_planner.

Following testing, both databases were checked against the original academic record baseline.

| Verification | Test Database | Development Database |
|---|---:|---:|
| Total academic records | 11 | 11 |
| Student 1 academic records | 6 | 6 |
| Student 1 earned credits | 18 | 18 |
| Student 2 academic records | 5 | 5 |
| Student 2 earned credits | 15 | 15 |

An additional development record matching the manual testing scenario was identified and removed using a targeted database transaction.

The final regression suite was executed again after cleanup, and all 269 tests passed.

### Testing Limitations

- Integration tests depend on the provided demonstration dataset and its expected student, course and academic term identifiers.
- Tests should be executed sequentially using the isolated test database.
- Academic grading and repeated-course policies are provisional demonstration policies.
- Successful test results do not establish exhaustive code coverage, production scalability or compliance with official university academic policies.

### Conclusion

FR-08 has been implemented and verified through manual testing, automated unit testing and automated integration testing.

All 269 automated tests passed successfully without regression.
