from ..models import Report, User


def can_view_report(user: User, report: Report) -> bool:
    """Lost reports: owner and admin only. Found reports: anyone while open, plus owner and admin."""
    if user.role == "admin" or report.reporter_id == user.id:
        return True
    return report.report_type == "found" and report.status == "open"


def is_lost_owner(user: User, report: Report) -> bool:
    return report.report_type == "lost" and report.reporter_id == user.id


def is_finder_of(user: User, report: Report) -> bool:
    return report.report_type == "found" and report.reporter_id == user.id and user.role == "finder"
