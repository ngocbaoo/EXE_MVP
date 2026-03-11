from sqlalchemy.orm import Session as DbSession
from typing import Optional
from app.domain.entities.report import Report
from app.db.models import ReportModel
from app.ports.repositories import ReportRepositoryPort

class SQLiteReportRepository(ReportRepositoryPort):
    def __init__(self, db: DbSession):
        self.db = db

    def save(self, report: Report) -> Report:
        db_report = self.db.query(ReportModel).filter(ReportModel.id == report.id).first()
        if not db_report:
            db_report = ReportModel(
                id=report.id,
                session_id=report.session_id,
                overall_score=report.overall_score,
                full_report_json=report.full_report_json,
                created_at=report.created_at
            )
            self.db.add(db_report)
        else:
            db_report.overall_score = report.overall_score
            db_report.full_report_json = report.full_report_json

        self.db.commit()
        return report

    def get_by_session_id(self, session_id: str) -> Optional[Report]:
        db_report = self.db.query(ReportModel).filter(ReportModel.session_id == session_id).first()
        if not db_report:
            return None
        return Report(
            id=db_report.id,
            session_id=db_report.session_id,
            overall_score=db_report.overall_score,
            full_report_json=db_report.full_report_json,
            created_at=db_report.created_at
        )
