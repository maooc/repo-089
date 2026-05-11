from datetime import datetime
from typing import Dict, Any, Optional, List
from sqlalchemy.orm import Session
from flask import current_app

from app import db
from app.models import SearchDocument, SearchTerm, InvertedIndex, IndexJob, IndexStatsSnapshot


class TriggerOperation:
    BATCH_IMPORT = 'batch_import'
    BATCH_CREATE = 'batch_create'
    DELETE = 'delete'
    ARCHIVE = 'archive'
    REBUILD = 'rebuild'
    MANUAL = 'manual'


class SnapshotService:
    def __init__(self, session: Session = None):
        self.session = session if session else db.session
    
    def capture_snapshot(self, 
                         trigger_operation: str,
                         trigger_details: Optional[Dict[str, Any]] = None,
                         commit: bool = True) -> IndexStatsSnapshot:
        total_documents = SearchDocument.query.count()
        total_terms = SearchTerm.query.count()
        total_index_entries = InvertedIndex.query.count()
        
        last_rebuild_job = IndexJob.query.filter_by(
            job_type='rebuild'
        ).order_by(IndexJob.created_at.desc()).first()
        
        snapshot = IndexStatsSnapshot(
            total_documents=total_documents,
            total_terms=total_terms,
            total_index_entries=total_index_entries,
            trigger_operation=trigger_operation
        )
        
        if trigger_details:
            snapshot.set_trigger_details(trigger_details)
        
        if last_rebuild_job:
            snapshot.last_rebuild_status = last_rebuild_job.status
            snapshot.last_rebuild_documents_indexed = self._extract_rebuild_count(last_rebuild_job.message)
            snapshot.last_rebuild_total_terms = self._extract_rebuild_terms(last_rebuild_job.message)
            snapshot.last_rebuild_started_at = last_rebuild_job.started_at
            snapshot.last_rebuild_completed_at = last_rebuild_job.completed_at
            if last_rebuild_job.status == 'failed':
                snapshot.last_rebuild_error_message = last_rebuild_job.message
        
        self.session.add(snapshot)
        
        if commit:
            self.session.commit()
        
        return snapshot
    
    def _extract_rebuild_count(self, message: Optional[str]) -> Optional[int]:
        if not message:
            return None
        
        import re
        match = re.search(r'(\d+)\s+documents?', message, re.IGNORECASE)
        if match:
            return int(match.group(1))
        return None
    
    def _extract_rebuild_terms(self, message: Optional[str]) -> Optional[int]:
        if not message:
            return None
        
        import re
        match = re.search(r'(\d+)\s+terms?', message, re.IGNORECASE)
        if match:
            return int(match.group(1))
        return None
    
    def get_latest_snapshots(self, limit: int = 10) -> List[IndexStatsSnapshot]:
        return IndexStatsSnapshot.get_latest_snapshots(limit)
    
    def get_snapshots_by_operation(self, operation: str, limit: int = 10) -> List[IndexStatsSnapshot]:
        return IndexStatsSnapshot.get_snapshots_by_operation(operation, limit)
    
    def get_snapshot_by_id(self, snapshot_id: int) -> Optional[IndexStatsSnapshot]:
        return IndexStatsSnapshot.query.get(snapshot_id)
    
    def get_snapshots_paginated(self, page: int = 1, per_page: int = 20) -> Dict[str, Any]:
        pagination = IndexStatsSnapshot.query.order_by(
            IndexStatsSnapshot.created_at.desc()
        ).paginate(page=page, per_page=per_page, error_out=False)
        
        return {
            'items': [s.to_dict() for s in pagination.items],
            'total': pagination.total,
            'page': pagination.page,
            'per_page': pagination.per_page,
            'pages': pagination.pages,
            'has_next': pagination.has_next,
            'has_prev': pagination.has_prev
        }
    
    def cleanup_old_snapshots(self, keep_count: int = 100) -> int:
        total = IndexStatsSnapshot.query.count()
        if total <= keep_count:
            return 0
        
        latest_ids = [
            s.id for s in IndexStatsSnapshot.query.order_by(
                IndexStatsSnapshot.created_at.desc()
            ).limit(keep_count).all()
        ]
        
        to_delete = IndexStatsSnapshot.query.filter(
            IndexStatsSnapshot.id.notin_(latest_ids)
        ).all()
        
        delete_count = len(to_delete)
        for s in to_delete:
            self.session.delete(s)
        
        self.session.commit()
        return delete_count


default_snapshot_service = SnapshotService()
