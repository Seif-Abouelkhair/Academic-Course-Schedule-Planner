from flask import (
    Blueprint,
    render_template,
    request,
    flash,
    redirect,
    url_for,
    abort
)

from ..services.semester_plan_service import SemesterPlanService
from ..services.plan_comparison_service import PlanComparisonService
from ..services.plan_duplication_service import PlanDuplicationService

from ..utils.auth_decorators import (
    role_required,
    get_current_student_id
)


semester_plan_bp = Blueprint(
    "semester_plans",
    __name__,
    url_prefix="/student/semester-plans"
)


def _flash_all(messages, category):

    for message in messages:
        flash(message, category)


def _redirect_to_plan(plan_id, requested_section_id=None):

    # FR-14: Ask the plan page for alternatives to a refused section.
    # url_for leaves the parameter out of the address when it is None.
    return redirect(
        url_for(
            "semester_plans.plan_details",
            plan_id=plan_id,
            requested=requested_section_id
        )
    )


def _require_plan(service, student_id, plan_id):

    # Ownership: the repository only returns the student's own plan.
    plan = service.get_plan(student_id, plan_id)

    if plan is None:
        abort(404)

    return plan


# FR-09: List the student's semester plans
@semester_plan_bp.route("", methods=["GET"])
@role_required("student")
def list_plans():

    student_id = get_current_student_id()

    service = SemesterPlanService()

    return render_template(
        "student/semester_plans.html",
        plans=service.get_plans(student_id)
    )


# FR-09: Create a semester plan
@semester_plan_bp.route("/new", methods=["GET", "POST"])
@role_required("student")
def create_plan():

    student_id = get_current_student_id()

    service = SemesterPlanService()

    form_data = {
        "term_id": "",
        "plan_name": "",
        "is_preferred": ""
    }

    if request.method == "POST":

        form_data = {
            "term_id": request.form.get("term_id", ""),
            "plan_name": request.form.get("plan_name", ""),
            "is_preferred": request.form.get("is_preferred", "")
        }

        success, messages, plan_id = service.create_plan(
            student_id=student_id,
            term_id=form_data["term_id"],
            plan_name=form_data["plan_name"],
            is_preferred=form_data["is_preferred"]
        )

        if success:

            _flash_all(messages, "success")

            return _redirect_to_plan(plan_id)

        _flash_all(messages, "error")

    return render_template(
        "student/semester_plan_form.html",
        terms=service.get_available_terms(),
        form_data=form_data
    )


# FR-25: Compare two of the student's own plans side by side
@semester_plan_bp.route("/compare", methods=["GET"])
@role_required("student")
def compare_plans():

    student_id = get_current_student_id()

    service = PlanComparisonService()

    first_id, second_id, errors = service.validate_selection(
        request.args.get("first"),
        request.args.get("second")
    )

    if errors:
        _flash_all(errors, "error")
        return redirect(url_for("semester_plans.list_plans"))

    comparison = service.compare(student_id, first_id, second_id)

    if comparison is None:
        abort(404)

    return render_template(
        "student/semester_plan_compare.html",
        comparison=comparison,
        plans=service.get_plans(student_id)
    )


# FR-27: Duplicate an owned plan into a new draft
@semester_plan_bp.route(
    "/<int:plan_id>/duplicate",
    methods=["GET", "POST"]
)
@role_required("student")
def duplicate_plan(plan_id):

    student_id = get_current_student_id()

    service = PlanDuplicationService()

    plan = service.get_plan(student_id, plan_id)

    if plan is None:
        abort(404)

    form_data = {"plan_name": service.suggest_name(plan)}

    if request.method == "POST":

        form_data["plan_name"] = request.form.get("plan_name", "")

        success, messages, warnings, new_plan_id = service.duplicate(
            student_id,
            plan_id,
            form_data["plan_name"]
        )

        if success:
            _flash_all(messages, "success")
            _flash_all(warnings, "warning")
            return _redirect_to_plan(new_plan_id)

        _flash_all(messages, "error")
        _flash_all(warnings, "warning")

    return render_template(
        "student/semester_plan_duplicate.html",
        plan=plan,
        form_data=form_data
    )


# FR-09 to FR-15: Plan details, conflicts, alternatives and review flags
@semester_plan_bp.route("/<int:plan_id>", methods=["GET"])
@role_required("student")
def plan_details(plan_id):

    student_id = get_current_student_id()

    service = SemesterPlanService()

    details = service.get_plan_details(
        student_id,
        plan_id,
        requested_section_id=request.args.get("requested")
    )

    if details is None:
        abort(404)

    return render_template(
        "student/semester_plan_details.html",
        **details
    )


# FR-13: Weekly timetable with highlighted conflicts
@semester_plan_bp.route("/<int:plan_id>/timetable", methods=["GET"])
@role_required("student")
def weekly_timetable(plan_id):

    student_id = get_current_student_id()

    service = SemesterPlanService()

    details = service.get_plan_details(student_id, plan_id)

    if details is None:
        abort(404)

    return render_template(
        "student/weekly_timetable.html",
        **details
    )


# FR-15: Save a plan and accept its current section details
@semester_plan_bp.route("/<int:plan_id>/save", methods=["POST"])
@role_required("student")
def save_plan(plan_id):

    student_id = get_current_student_id()

    service = SemesterPlanService()

    _require_plan(service, student_id, plan_id)

    success, messages, warnings = service.save_plan(student_id, plan_id)

    _flash_all(messages, "success" if success else "error")
    _flash_all(warnings, "warning")

    return _redirect_to_plan(plan_id)


# FR-09: Mark a plan as preferred
@semester_plan_bp.route("/<int:plan_id>/preferred", methods=["POST"])
@role_required("student")
def set_preferred(plan_id):

    student_id = get_current_student_id()

    service = SemesterPlanService()

    _require_plan(service, student_id, plan_id)

    success, messages = service.set_preferred_plan(student_id, plan_id)

    _flash_all(messages, "success" if success else "error")

    return _redirect_to_plan(plan_id)


# FR-10: Add a section to a plan
@semester_plan_bp.route("/<int:plan_id>/sections/add", methods=["POST"])
@role_required("student")
def add_section(plan_id):

    student_id = get_current_student_id()

    service = SemesterPlanService()

    _require_plan(service, student_id, plan_id)

    section_id = request.form.get("section_id", "")

    success, messages, warnings = service.add_section(
        student_id,
        plan_id,
        section_id
    )

    _flash_all(messages, "success" if success else "error")
    _flash_all(warnings, "warning")

    return _redirect_to_plan(
        plan_id,
        requested_section_id=None if success else section_id
    )


# FR-11: Remove a section from a plan
@semester_plan_bp.route(
    "/<int:plan_id>/sections/<int:section_id>/remove",
    methods=["POST"]
)
@role_required("student")
def remove_section(plan_id, section_id):

    student_id = get_current_student_id()

    service = SemesterPlanService()

    _require_plan(service, student_id, plan_id)

    success, messages = service.remove_section(
        student_id,
        plan_id,
        section_id
    )

    _flash_all(messages, "success" if success else "error")

    return _redirect_to_plan(plan_id)


# FR-11: Replace a section with another section of the same course
@semester_plan_bp.route(
    "/<int:plan_id>/sections/<int:section_id>/replace",
    methods=["POST"]
)
@role_required("student")
def replace_section(plan_id, section_id):

    student_id = get_current_student_id()

    service = SemesterPlanService()

    _require_plan(service, student_id, plan_id)

    new_section_id = request.form.get("new_section_id", "")

    success, messages, warnings = service.replace_section(
        student_id,
        plan_id,
        section_id,
        new_section_id
    )

    _flash_all(messages, "success" if success else "error")
    _flash_all(warnings, "warning")

    return _redirect_to_plan(
        plan_id,
        requested_section_id=None if success else new_section_id
    )
