from flask import (
    Blueprint,
    abort,
    render_template,
    request
)

from ..services.hypothetical_gpa_service import (
    GRADE_FIELD_PREFIX,
    HypotheticalGPAService
)
from ..utils.auth_decorators import (
    role_required,
    get_current_student_id
)


gpa_calculator_bp = Blueprint(
    "gpa_calculator",
    __name__,
    url_prefix="/student/gpa-calculator"
)


# FR-26: Estimate a future GPA from hypothetical grades (nothing is saved)
@gpa_calculator_bp.route("", methods=["GET", "POST"])
@role_required("student")
def calculator():

    student_id = get_current_student_id()

    service = HypotheticalGPAService()

    plan_id = request.values.get("plan_id", "").strip()

    selection = None

    if plan_id:

        # Ownership: only the student's own plan is returned.
        selection = service.get_planned_courses(student_id, plan_id)

        if selection is None:
            abort(404)

    grade_options, scale_error = service.get_grade_options()

    result = None
    errors = []

    submitted = {
        key: value
        for key, value in request.form.items()
        if key.startswith(GRADE_FIELD_PREFIX)
    }

    if request.method == "POST":

        if selection is None:
            errors.append("Please select one of your semester plans.")
        else:
            result = service.calculate(student_id, plan_id, request.form)
            errors = result["errors"]

    return render_template(
        "student/gpa_calculator.html",
        plans=service.get_plan_options(student_id),
        plan_id=plan_id,
        selection=selection,
        grade_options=grade_options,
        scale_error=scale_error,
        submitted=submitted,
        result=result if result and not result["errors"] else None,
        errors=errors
    )
