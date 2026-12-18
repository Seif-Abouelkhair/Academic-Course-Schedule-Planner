from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..services.admin_report_service import AdminReportService
from ..services.admin_course_service import AdminCourseService, CourseAdminError, CourseNotFound
from ..services.admin_section_service import AdminSectionService, SectionAdminError, SectionNotFound
from ..services.admin_prerequisite_service import AdminPrerequisiteService
from ..services.grading_rule_service import GradingRuleService
from ..services.academic_rule_errors import AcademicRuleError, AcademicRuleNotFound
from ..repositories.audit_repository import AuditRepository
from ..utils.auth_decorators import role_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.get("/courses")
@role_required("admin")
def courses():
    return render_template("admin/courses.html", **AdminCourseService().catalog(request.args))


@admin_bp.route("/courses/new", methods=["GET", "POST"])
@role_required("admin")
def new_course():
    service = AdminCourseService()
    if request.method == "POST":
        try:
            service.create(request.form)
        except CourseAdminError as exc:
            return render_template("admin/course_form.html", course=request.form,
                                   edit=False, error=str(exc)), 400
        flash("Course created successfully.", "success")
        return redirect(url_for("admin.courses"))
    return render_template("admin/course_form.html", course={}, edit=False)


@admin_bp.route("/courses/<int:course_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_course(course_id):
    service = AdminCourseService()
    try:
        course = service.get_course(course_id)
        if request.method == "POST":
            try:
                service.update(course_id, request.form)
            except CourseNotFound:
                abort(404)
            except CourseAdminError as exc:
                course.update({key: request.form.get(key, "") for key in (
                    "course_code", "course_title", "department", "credit_hours", "description"
                )})
                return render_template("admin/course_form.html", course=course,
                                       edit=True, error=str(exc)), 400
            flash("Course updated successfully.", "success")
            return redirect(url_for("admin.courses"))
    except CourseNotFound:
        abort(404)
    return render_template("admin/course_form.html", course=course, edit=True)


@admin_bp.post("/courses/<int:course_id>/status")
@role_required("admin")
def course_status(course_id):
    try:
        AdminCourseService().set_active(
            course_id, request.form.get("action"), request.form.get("confirm")
        )
    except CourseNotFound:
        abort(404)
    except CourseAdminError as exc:
        flash(str(exc), "error")
    else:
        flash("Course status updated.", "success")
    return redirect(url_for("admin.edit_course", course_id=course_id))


@admin_bp.post("/courses/<int:course_id>/delete")
@role_required("admin")
def delete_course(course_id):
    try:
        AdminCourseService().delete(course_id, request.form.get("confirm"))
    except CourseNotFound:
        abort(404)
    except CourseAdminError as exc:
        flash(str(exc), "error")
        return redirect(url_for("admin.edit_course", course_id=course_id))
    flash("Course deleted successfully.", "success")
    return redirect(url_for("admin.courses"))


@admin_bp.get("/sections")
@role_required("admin")
def sections():
    service = AdminSectionService()
    term = request.args.get("term_id", "")
    try:
        rows = service.list_sections(term)
        error = None
    except SectionAdminError as exc:
        rows, error = [], str(exc)
    return render_template("admin/sections.html", sections=rows,
                           selected_term=term, error=error, **service.options())


def _meeting_rows(form):
    keys = ("day_of_week", "start_time", "end_time", "location")
    columns = [form.getlist(key) for key in keys]
    if len({len(column) for column in columns}) != 1:
        raise SectionAdminError("Incomplete meeting information.")
    return [dict(zip(keys, row)) for row in zip(*columns)]


def _section_form(section_id=None):
    service = AdminSectionService()
    try:
        section, meetings = service.get_section(section_id) if section_id is not None else (
            {"is_active": 1}, []
        )
    except SectionNotFound:
        abort(404)
    error = None
    if request.method == "POST":
        try:
            meetings = _meeting_rows(request.form)
            service.save(request.form, meetings, section_id)
        except SectionNotFound:
            abort(404)
        except SectionAdminError as exc:
            error = str(exc)
            section = dict(request.form)
        else:
            flash("Section saved successfully.", "success")
            return redirect(url_for("admin.sections"))
    return render_template("admin/section_form.html", section=section, meetings=meetings,
                           section_id=section_id, error=error, **service.options()), (400 if error else 200)


@admin_bp.route("/sections/new", methods=["GET", "POST"])
@role_required("admin")
def new_section():
    return _section_form()


@admin_bp.route("/sections/<int:section_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_section(section_id):
    return _section_form(section_id)


@admin_bp.get("/prerequisites")
@role_required("admin")
def prerequisites():
    service = AdminPrerequisiteService()
    return render_template("admin/prerequisites.html", relationships=service.repository.relationships(),
                           **service.options())


@admin_bp.post("/prerequisites")
@role_required("admin")
def create_prerequisite():
    try:
        AdminPrerequisiteService().save(
            g.current_admin["admin_id"], request.form.get("course_id"),
            request.form.get("prerequisite_id"), request.form.get("minimum_grade"),
            "1", create=True,
        )
    except AcademicRuleError as exc:
        flash(str(exc), "error")
    else:
        flash("Prerequisite created.", "success")
    return redirect(url_for("admin.prerequisites"))


@admin_bp.post("/prerequisites/<int:course_id>/<int:prerequisite_id>")
@role_required("admin")
def update_prerequisite(course_id, prerequisite_id):
    try:
        AdminPrerequisiteService().save(
            g.current_admin["admin_id"], course_id, prerequisite_id,
            request.form.get("minimum_grade"), request.form.get("is_active"), create=False,
        )
    except AcademicRuleNotFound:
        abort(404)
    except AcademicRuleError as exc:
        flash(str(exc), "error")
    else:
        flash("Prerequisite updated.", "success")
    return redirect(url_for("admin.prerequisites"))


@admin_bp.get("/grading-rules")
@role_required("admin")
def grading_rules():
    service = GradingRuleService()
    return render_template("admin/grading_rules.html", scales=service.repository.scales(),
                           policies=service.POLICIES)


def _grading_form(scale_id=None):
    service = GradingRuleService()
    try:
        scale, entries = service.get(scale_id) if scale_id is not None else (
            {"repeat_policy": "all_attempts", "is_active": 0}, []
        )
    except AcademicRuleNotFound:
        abort(404)
    error = None
    if request.method == "POST":
        keys = ("letter_grade", "grade_points", "min_percentage", "max_percentage",
                "include_in_gpa", "earns_credit")
        columns = [request.form.getlist(key) for key in keys]
        try:
            if len({len(column) for column in columns}) != 1:
                raise AcademicRuleError("Incomplete grade definitions.")
            entries = [dict(zip(keys, row)) for row in zip(*columns)]
            service.save(g.current_admin["admin_id"], request.form, entries, scale_id)
        except AcademicRuleNotFound:
            abort(404)
        except AcademicRuleError as exc:
            error = str(exc)
            scale.update({key: request.form.get(key, "") for key in (
                "scale_name", "description", "repeat_policy"
            )})
        else:
            flash("Grading scale saved.", "success")
            return redirect(url_for("admin.grading_rules"))
    return render_template("admin/grading_form.html", scale=scale, entries=entries,
                           scale_id=scale_id, policies=service.POLICIES, error=error), (400 if error else 200)


@admin_bp.route("/grading-rules/new", methods=["GET", "POST"])
@role_required("admin")
def new_grading_scale():
    return _grading_form()


@admin_bp.route("/grading-rules/<int:scale_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_grading_scale(scale_id):
    return _grading_form(scale_id)


@admin_bp.post("/grading-rules/<int:scale_id>/activate")
@role_required("admin")
def activate_grading_scale(scale_id):
    try:
        GradingRuleService().activate(g.current_admin["admin_id"], scale_id,
                                      request.form.get("confirm"))
    except AcademicRuleNotFound:
        abort(404)
    except AcademicRuleError as exc:
        flash(str(exc), "error")
    else:
        flash("Grading scale activated.", "success")
    return redirect(url_for("admin.grading_rules"))


@admin_bp.get("/academic-rule-audit")
@role_required("admin")
def academic_rule_audit():
    return render_template("admin/academic_rule_audit.html", rows=AuditRepository().recent())


@admin_bp.get("/reports")
@role_required("admin")
def reports():
    report = AdminReportService().generate(
        request.args.get("report", "offerings"), request.args.get("term_id", "")
    )
    return render_template("admin/reports.html", **report), (400 if report["error"] else 200)
