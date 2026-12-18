from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from ..services.admin_course_service import AdminCourseService, CourseAdminError, CourseNotFound
from ..services.admin_section_service import AdminSectionService, SectionAdminError, SectionNotFound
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
