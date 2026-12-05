# Authorization and Access Control Guide

## 1. Purpose

This document defines the shared authentication and authorization mechanism for the Academic Course & Schedule Planner.

It supports FR-03 (Role-Based Access Control) and contributes to NFR-04 (Security).

All team members must follow these authorization guidelines when implementing protected application features.

## 2. Supported Roles

| Role | Database Value |
|---|---|
| Student | student |
| Administrator | admin |

Student accounts are created through the registration functionality. Public registration does not allow users to select the administrator role.

## 3. Architecture

The authorization mechanism follows the project's MVC architecture and uses the Repository and Factory design patterns.

Relevant files:

- src/app/utils/auth_decorators.py
- src/app/repositories/user_repository.py
- src/app/repositories/repository_factory.py
- src/app/controllers/auth_controller.py
- src/app/controllers/home_controller.py
- src/app/templates/errors/403.html
- src/app/__init__.py

Database tables:

- Users
- Students
- Administrators

## 4. Authentication and Authorization Decorators

### 4.1 login_required

The login_required decorator verifies that:

- An authenticated session exists.
- The associated user exists in the database.
- The user's database role is supported.
- The corresponding student or administrator record exists.

Unauthenticated users are redirected to the login page.

### 4.2 role_required

The role_required decorator verifies authentication and checks whether the user's current database role is permitted to access the requested operation.

Supported configurations:

- @role_required("student")
- @role_required("admin")
- @role_required("student", "admin")

Unauthorized authenticated users receive HTTP 403 Forbidden.

The database role is authoritative. Incorrect or outdated session role information cannot grant additional permissions.

## 5. Authenticated Request Identity

The authorization decorators provide the following request-context variables:

| Variable | Purpose |
|---|---|
| g.current_user | Authenticated user information |
| g.current_student | Authenticated student record |
| g.current_admin | Authenticated administrator record |

Password hashes are excluded from the authenticated request identity.

These variables must only be used after successful authorization.

## 6. Student Ownership Protection

The following reusable functions are available:

- get_current_student_id()
- require_student_ownership(student_id)

The get_current_student_id function returns the authenticated student's database identifier.

The require_student_ownership function verifies that a requested student identifier matches the authenticated student's identifier.

Student-specific queries must use the authenticated student's identity instead of trusting identifiers supplied through forms, query parameters, or URLs.

When accessing an existing semester plan or completed course record, the repository or service must verify that the requested record belongs to the authenticated student.

Role verification alone is not sufficient to enforce record ownership.

## 7. Team Implementation Guidelines

### 7.1 Seif — Authentication and Academic Records

Assigned requirements:

- FR-01: User Registration
- FR-02: Login and Logout
- FR-03: Role-Based Access Control
- FR-08: Maintain Completed Courses

FR-08 must restrict students to their own completed courses and academic records.

### 7.2 Mohab — Course Catalog

Assigned requirements:

- FR-04: Browse Course Catalog
- FR-05: Search and Filter Courses
- FR-06: View Course Details
- FR-07: Check Prerequisite Eligibility

Student-specific catalog and prerequisite operations must use student authorization.

Prerequisite eligibility must be calculated using the authenticated student's completed courses.

Any shared catalog functionality must enforce the appropriate role-specific visibility rules.

### 7.3 Eyad — Semester Planning

Assigned requirements:

- FR-09: Create Semester Plan
- FR-10: Add Course Section to Plan
- FR-11: Remove or Replace a Planned Section
- FR-12: Detect Schedule Conflicts

All student semester planning operations must require the student role.

Every semester plan must be associated with the authenticated student's identifier.

Viewing, updating, deleting, or modifying a semester plan must verify ownership of the requested plan before performing the operation.

## 8. Security Rules

All team members must follow these rules:

1. Protect restricted controller routes using authorization decorators.
2. Verify authorization for both GET and POST operations.
3. Do not rely on hidden buttons or frontend restrictions for security.
4. Do not trust student identifiers supplied by the browser.
5. Verify ownership before accessing or modifying private records.
6. Keep database queries inside repositories.
7. Use parameterized SQL queries.
8. Keep CSRF protection enabled for state-changing requests.
9. Never store plaintext passwords.
10. Never commit private environment configuration files.
11. Return appropriate HTTP status codes for unauthorized operations.
12. Test unauthorized direct URL access.

## 9. Error Handling

Unauthorized authenticated requests return HTTP 403 Forbidden.

A custom Access Denied page provides navigation back to the appropriate dashboard or home page.

Unauthenticated requests to protected routes redirect to the login page.

## 10. Cache Protection

Dynamic application responses include the following HTTP headers:

- Cache-Control: no-store, no-cache, must-revalidate, private, max-age=0
- Pragma: no-cache
- Expires: 0

Static resources retain their normal caching behavior.

Cache protection reduces the risk of sensitive content being restored from the browser cache. Server-side authorization remains mandatory for every protected operation.

## 11. Automated Testing

The authorization mechanism is verified using:

- tests/test_rbac.py
- tests/test_rbac_integration.py

Unit tests use mocked repositories.

Integration tests use the isolated academic_planner_test database and Flask test client.

Ownership integration tests use test-only routes that are not registered in the normal application.

## 12. Current Scope and Limitations

The shared RBAC mechanism is implemented for the current Phase 4 scope.

Additional protected routes must explicitly apply the authorization mechanism as new functionality is implemented.

Actual completed-course and semester-plan ownership enforcement must be verified during the implementation and integration of those features.

Production HTTPS configuration, login rate limiting, and server-side session revocation are not currently implemented.