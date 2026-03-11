from app.ports.repositories import ReportRepositoryPort
from app.schemas.report import FinalReport
from fastapi import HTTPException

class GetReportUseCase:
    def __init__(self, report_repo: ReportRepositoryPort):
        self.report_repo = report_repo

    def execute(self, session_id: str) -> FinalReport:
        report = self.report_repo.get_by_session_id(session_id)
        if not report:
            raise HTTPException(status_code=404, detail="Khong tim thay bao cao")

        return FinalReport(
            overall_score=report.overall_score,
            full_report_json=report.full_report_json
        )
