from datetime import datetime
from typing import Dict, Any, Optional
from app import db


class IndexStatsSnapshot(db.Model):
    __tablename__ = 'index_stats_snapshots'
    
    id = db.Column(db.Integer, primary_key=True)
    
    total_documents = db.Column(db.Integer, nullable=False, default=0)
    total_terms = db.Column(db.Integer, nullable=False, default=0)
    total_index_entries = db.Column(db.Integer, nullable=False, default=0)
    
    last_rebuild_status = db.Column(db.String(20), nullable=True)
    last_rebuild_documents_indexed = db.Column(db.Integer, nullable=True)
    last_rebuild_total_terms = db.Column(db.Integer, nullable=True)
    last_rebuild_started_at = db.Column(db.DateTime, nullable=True)
    last_rebuild_completed_at = db.Column(db.DateTime, nullable=True)
    last_rebuild_error_message = db.Column(db.Text, nullable=True)
    
    trigger_operation = db.Column(db.String(50), nullable=False, index=True)
    trigger_details = db.Column(db.Text, nullable=True)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'id': self.id,
            'total_documents': self.total_documents,
            'total_terms': self.total_terms,
            'total_index_entries': self.total_index_entries,
            'last_rebuild': {
                'status': self.last_rebuild_status,
                'documents_indexed': self.last_rebuild_documents_indexed,
                'total_terms': self.last_rebuild_total_terms,
                'started_at': self.last_rebuild_started_at.isoformat() if self.last_rebuild_started_at else None,
                'completed_at': self.last_rebuild_completed_at.isoformat() if self.last_rebuild_completed_at else None,
                'error_message': self.last_rebuild_error_message
            },
            'trigger': {
                'operation': self.trigger_operation,
                'details': self._parse_trigger_details()
            },
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }
    
    def _parse_trigger_details(self) -> Optional[Dict[str, Any]]:
        import json
        if self.trigger_details:
            try:
                return json.loads(self.trigger_details)
            except (ValueError, TypeError):
                return {'raw': self.trigger_details}
        return None
    
    def set_trigger_details(self, details: Dict[str, Any]) -> None:
        import json
        if details:
            self.trigger_details = json.dumps(details, ensure_ascii=False)
        else:
            self.trigger_details = None
    
    @staticmethod
    def get_latest_snapshots(limit: int = 10) -> list:
        return IndexStatsSnapshot.query.order_by(
            IndexStatsSnapshot.created_at.desc()
        ).limit(limit).all()
    
    @staticmethod
    def get_snapshots_by_operation(operation: str, limit: int = 10) -> list:
        return IndexStatsSnapshot.query.filter_by(
            trigger_operation=operation
        ).order_by(
            IndexStatsSnapshot.created_at.desc()
        ).limit(limit).all()
    
    def __repr__(self):
        return f'<IndexStatsSnapshot id={self.id}, total_documents={self.total_documents}, operation={self.trigger_operation}>'
