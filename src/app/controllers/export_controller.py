from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    flash,
    g,
    redirect,
    url_for
)

from ..services.academic_record_export_service import (
    AcademicRecordExportService
)
from ..services.calendar_export_service import (
    DEFAULT_CALENDAR_TIMEZONE,
    CalendarExportService
)
from ..utils.auth_decorators import (
    role_required,
    get_current_student_id
)


export_bp = Blueprint(
    "exports",
    __name__,
    url_prefix="/student/exports"
)


def _attachment(content, content_type, filename):

    response = Response(content, content_type=content_type)

    response.headers["Content-Disposition"] = (
        f'attachment; filename="{filename}"'
    )
    response.headers["X-Content-Type-Options"] = "nosniff"

    return response


# FR-23: Download the authenticated student's own academic record as CSV
@export_bp.route("/academic-record.csv", methods=["GET"])
@role_required("student")
def academic_record_csv():

    # Ownership: the student comes from the session, never from the request.
    student_id = get_current_student_id()

    service = AcademicRecordExportService()

    content = service.build_csv(student_id)

    filename = service.build_filename(
        g.current_student.get("student_number")
    )

    # UTF-8 byte order mark so spreadsheet applications detect the encoding.
    return _attachment(
        ("\ufeff" + content).encode("utf-8"),
        "text/csv; charset=utf-8",
        filename
    )


# FR-24: Download one of the student's own plans as an iCalendar file
@export_bp.route(
    "/semester-plans/<int:plan_id>/calendar.ics",
    methods=["GET"]
)
@role_required("student")
def semester_plan_calendar(plan_id):

    student_id = get_current_student_id()

    service = CalendarExportService(
        timezone_name=current_app.config.get(
            "CALENDAR_TIMEZONE",
            DEFAULT_CALENDAR_TIMEZONE
        )
    )

    export = service.build_calendar(student_id, plan_id)

    if export is None:
        abort(404)

    if export.event_count == 0:

        message = (
            "This plan has no verified meeting times to export, so no "
            "calendar file was created."
        )

        if export.skipped_sections:
            message += (
                " Sections without complete meeting times: "
                + ", ".join(export.skipped_sections) + "."
            )

        flash(message, "error")

        return redirect(
            url_for("semester_plans.plan_details", plan_id=plan_id)
        )

    return _attachment(
        export.content.encode("utf-8"),
        "text/calendar; charset=utf-8",
        export.filename
    )
