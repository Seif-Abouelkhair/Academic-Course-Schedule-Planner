from flask import (
    Blueprint,
    render_template,
    request,
    flash,
    redirect,
    url_for,
    abort
)

from ..services.academic_record_service import (
    AcademicRecordService
)

from ..services.graduation_service import GraduationService
from ..services.prerequisite_summary_service import PrerequisiteSummaryService

from ..utils.auth_decorators import (
    role_required,
    get_current_student_id
)


academic_progress_bp = Blueprint(
    "academic_progress",
    __name__,
    url_prefix="/student"
)


# FR-22: Graduation progress overview
@academic_progress_bp.route(
    "/graduation-progress",
    methods=["GET"]
)
@role_required("student")
def graduation_progress():

    student_id = get_current_student_id()

    return render_template(
        "student/graduation_progress.html",
        graduation=GraduationService().get_graduation_progress(
            student_id
        )
    )


# FR-08: View completed courses
@academic_progress_bp.route(
    "/completed-courses",
    methods=["GET"]
)
@role_required("student")
def completed_courses():

    student_id = get_current_student_id()

    service = AcademicRecordService()

    summary = service.get_academic_summary(
        student_id
    )

    selection = service.get_semester_selection(student_id, request.args.get("term_id"))
    prerequisite_summary = PrerequisiteSummaryService().summarize(
        student_id, summary["progress"].get("program_id"), summary["records"]
    )
    return render_template(
        "student/completed_courses.html",
        summary=summary,
        selection=selection,
        prerequisite_summary=prerequisite_summary
    )


# FR-08: Add completed course
@academic_progress_bp.route(
    "/completed-courses/add",
    methods=["GET", "POST"]
)
@role_required("student")
def add_completed_course():

    student_id = get_current_student_id()

    service = AcademicRecordService()

    options = service.get_form_options()

    form_data = {
        "course_id": "",
        "term_id": "",
        "grade": ""
    }

    if request.method == "POST":

        form_data = {
            "course_id": request.form.get(
                "course_id", ""
            ),
            "term_id": request.form.get(
                "term_id", ""
            ),
            "grade": request.form.get(
                "grade", ""
            )
        }

        success, messages = (
            service.add_completed_course(
                student_id=student_id,
                course_id=form_data["course_id"],
                term_id=form_data["term_id"],
                grade=form_data["grade"]
            )
        )

        if success:

            flash(messages[0], "success")

            return redirect(
                url_for(
                    "academic_progress.completed_courses"
                )
            )

        for message in messages:

            flash(message, "error")

    return render_template(
        "student/completed_course_form.html",
        options=options,
        form_data=form_data,
        mode="add",
        record=None
    )


# FR-08: Edit completed course
@academic_progress_bp.route(
    "/completed-courses/<int:completed_course_id>/edit",
    methods=["GET", "POST"]
)
@role_required("student")
def edit_completed_course(completed_course_id):

    student_id = get_current_student_id()

    service = AcademicRecordService()

    record = service.get_completed_course(
        student_id,
        completed_course_id
    )

    if record is None:

        abort(404)

    options = service.get_form_options()

    form_data = {
        "course_id": str(record["course_id"]),
        "term_id": str(record["term_id"]),
        "grade": record["grade"]
    }

    if request.method == "POST":

        form_data = {
            "course_id": request.form.get(
                "course_id", ""
            ),
            "term_id": request.form.get(
                "term_id", ""
            ),
            "grade": request.form.get(
                "grade", ""
            )
        }

        success, messages = (
            service.update_completed_course(
                student_id=student_id,
                completed_course_id=completed_course_id,
                course_id=form_data["course_id"],
                term_id=form_data["term_id"],
                grade=form_data["grade"]
            )
        )

        if success:

            flash(messages[0], "success")

            return redirect(
                url_for(
                    "academic_progress.completed_courses"
                )
            )

        for message in messages:

            flash(message, "error")

    return render_template(
        "student/completed_course_form.html",
        options=options,
        form_data=form_data,
        mode="edit",
        record=record
    )


# FR-08: Delete completed course
@academic_progress_bp.route(
    "/completed-courses/<int:completed_course_id>/delete",
    methods=["POST"]
)
@role_required("student")
def delete_completed_course(completed_course_id):

    student_id = get_current_student_id()

    service = AcademicRecordService()

    record = service.get_completed_course(
        student_id,
        completed_course_id
    )

    if record is None:

        abort(404)

    success, messages = (
        service.delete_completed_course(
            student_id=student_id,
            completed_course_id=completed_course_id
        )
    )

    for message in messages:

        flash(
            message,
            "success" if success else "error"
        )

    return redirect(
        url_for(
            "academic_progress.completed_courses"
        )
    )