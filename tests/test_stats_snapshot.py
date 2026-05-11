import pytest
import json
from app import db
from app.models import SearchDocument, SearchTerm, InvertedIndex, IndexJob, IndexStatsSnapshot
from app.services.indexer import default_indexer
from app.services.snapshot_service import default_snapshot_service, TriggerOperation, SnapshotService


class TestIndexStatsSnapshotModel:
    """测试 IndexStatsSnapshot 模型"""
    
    def test_create_snapshot(self, app):
        """测试创建快照"""
        with app.app_context():
            snapshot = IndexStatsSnapshot(
                total_documents=10,
                total_terms=50,
                total_index_entries=100,
                trigger_operation=TriggerOperation.MANUAL
            )
            db.session.add(snapshot)
            db.session.commit()
            
            assert snapshot.id is not None
            assert snapshot.total_documents == 10
            assert snapshot.total_terms == 50
            assert snapshot.total_index_entries == 100
            assert snapshot.trigger_operation == 'manual'
            assert snapshot.created_at is not None
    
    def test_snapshot_to_dict(self, app):
        """测试快照 to_dict 方法"""
        with app.app_context():
            snapshot = IndexStatsSnapshot(
                total_documents=10,
                total_terms=50,
                total_index_entries=100,
                last_rebuild_status='completed',
                last_rebuild_documents_indexed=10,
                last_rebuild_total_terms=50,
                trigger_operation=TriggerOperation.REBUILD
            )
            snapshot.set_trigger_details({
                'status': 'success',
                'documents_indexed': 10
            })
            db.session.add(snapshot)
            db.session.commit()
            
            snapshot_dict = snapshot.to_dict()
            
            assert snapshot_dict['id'] == snapshot.id
            assert snapshot_dict['total_documents'] == 10
            assert snapshot_dict['total_terms'] == 50
            assert snapshot_dict['total_index_entries'] == 100
            assert snapshot_dict['last_rebuild']['status'] == 'completed'
            assert snapshot_dict['last_rebuild']['documents_indexed'] == 10
            assert snapshot_dict['trigger']['operation'] == 'rebuild'
            assert snapshot_dict['trigger']['details']['status'] == 'success'
            assert 'created_at' in snapshot_dict
    
    def test_get_latest_snapshots(self, app):
        """测试获取最近的快照"""
        with app.app_context():
            for i in range(5):
                snapshot = IndexStatsSnapshot(
                    total_documents=i,
                    total_terms=i * 10,
                    total_index_entries=i * 20,
                    trigger_operation=TriggerOperation.MANUAL
                )
                db.session.add(snapshot)
            db.session.commit()
            
            snapshots = IndexStatsSnapshot.get_latest_snapshots(limit=3)
            
            assert len(snapshots) == 3
            assert snapshots[0].total_documents == 4
            assert snapshots[1].total_documents == 3
            assert snapshots[2].total_documents == 2
    
    def test_get_snapshots_by_operation(self, app):
        """测试按操作类型获取快照"""
        with app.app_context():
            for i in range(3):
                snapshot = IndexStatsSnapshot(
                    total_documents=i,
                    total_terms=0,
                    total_index_entries=0,
                    trigger_operation=TriggerOperation.DELETE
                )
                db.session.add(snapshot)
            
            for i in range(2):
                snapshot = IndexStatsSnapshot(
                    total_documents=i,
                    total_terms=0,
                    total_index_entries=0,
                    trigger_operation=TriggerOperation.REBUILD
                )
                db.session.add(snapshot)
            
            db.session.commit()
            
            delete_snapshots = IndexStatsSnapshot.get_snapshots_by_operation(TriggerOperation.DELETE, limit=10)
            rebuild_snapshots = IndexStatsSnapshot.get_snapshots_by_operation(TriggerOperation.REBUILD, limit=10)
            
            assert len(delete_snapshots) == 3
            assert len(rebuild_snapshots) == 2


class TestSnapshotService:
    """测试 SnapshotService"""
    
    def test_capture_snapshot(self, app):
        """测试捕获快照"""
        with app.app_context():
            doc = SearchDocument(
                title='Test Document',
                content='This is a test document content.',
                doc_type='test',
                tags='test'
            )
            db.session.add(doc)
            db.session.commit()
            
            default_indexer.index_document(doc)
            
            service = SnapshotService()
            snapshot = service.capture_snapshot(
                trigger_operation=TriggerOperation.MANUAL,
                trigger_details={'test': 'value'}
            )
            
            assert snapshot.id is not None
            assert snapshot.total_documents == 1
            assert snapshot.total_terms > 0
            assert snapshot.total_index_entries > 0
            assert snapshot.trigger_operation == 'manual'
            assert snapshot._parse_trigger_details() == {'test': 'value'}
    
    def test_capture_snapshot_with_rebuild_job(self, app):
        """测试捕获带有重建任务的快照"""
        with app.app_context():
            doc = SearchDocument(
                title='Test Document',
                content='This is a test document content.',
                doc_type='test',
                tags='test'
            )
            db.session.add(doc)
            db.session.commit()
            
            job = IndexJob(
                job_type='rebuild',
                status='completed',
                message='Successfully rebuilt index: 1 documents, 5 terms',
                started_at=db.func.now(),
                completed_at=db.func.now()
            )
            db.session.add(job)
            db.session.commit()
            
            service = SnapshotService()
            snapshot = service.capture_snapshot(
                trigger_operation=TriggerOperation.MANUAL
            )
            
            assert snapshot.last_rebuild_status == 'completed'
            assert snapshot.last_rebuild_documents_indexed == 1
            assert snapshot.last_rebuild_total_terms == 5
    
    def test_get_snapshots_paginated(self, app):
        """测试分页获取快照"""
        with app.app_context():
            for i in range(25):
                snapshot = IndexStatsSnapshot(
                    total_documents=i,
                    total_terms=0,
                    total_index_entries=0,
                    trigger_operation=TriggerOperation.MANUAL
                )
                db.session.add(snapshot)
            db.session.commit()
            
            service = SnapshotService()
            
            page1 = service.get_snapshots_paginated(page=1, per_page=10)
            page2 = service.get_snapshots_paginated(page=2, per_page=10)
            page3 = service.get_snapshots_paginated(page=3, per_page=10)
            
            assert page1['total'] == 25
            assert page1['page'] == 1
            assert page1['per_page'] == 10
            assert page1['pages'] == 3
            assert page1['has_next'] == True
            assert page1['has_prev'] == False
            assert len(page1['items']) == 10
            
            assert page2['page'] == 2
            assert page2['has_next'] == True
            assert page2['has_prev'] == True
            assert len(page2['items']) == 10
            
            assert page3['page'] == 3
            assert page3['has_next'] == False
            assert page3['has_prev'] == True
            assert len(page3['items']) == 5


class TestStatsSnapshotAPI:
    """测试统计快照 API"""
    
    def test_get_snapshots_empty(self, client):
        """测试获取空快照列表"""
        response = client.get('/api/stats/snapshots')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['total'] == 0
        assert data['page'] == 1
        assert data['per_page'] == 10
        assert data['snapshots'] == []
    
    def test_get_snapshots_with_data(self, client, app):
        """测试获取快照列表"""
        with app.app_context():
            for i in range(15):
                snapshot = IndexStatsSnapshot(
                    total_documents=i,
                    total_terms=i * 10,
                    total_index_entries=i * 20,
                    trigger_operation=TriggerOperation.MANUAL
                )
                db.session.add(snapshot)
            db.session.commit()
        
        response = client.get('/api/stats/snapshots?limit=5&page=2')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['total'] == 15
        assert data['page'] == 2
        assert data['per_page'] == 5
        assert data['pages'] == 3
        assert len(data['snapshots']) == 5
        assert data['snapshots'][0]['total_documents'] == 9
    
    def test_get_snapshots_filter_by_operation(self, client, app):
        """测试按操作类型筛选快照"""
        with app.app_context():
            for i in range(3):
                snapshot = IndexStatsSnapshot(
                    total_documents=i,
                    total_terms=0,
                    total_index_entries=0,
                    trigger_operation=TriggerOperation.REBUILD
                )
                db.session.add(snapshot)
            
            for i in range(5):
                snapshot = IndexStatsSnapshot(
                    total_documents=i,
                    total_terms=0,
                    total_index_entries=0,
                    trigger_operation=TriggerOperation.DELETE
                )
                db.session.add(snapshot)
            
            db.session.commit()
        
        response = client.get('/api/stats/snapshots?operation=rebuild')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['total'] == 3
        for s in data['snapshots']:
            assert s['trigger']['operation'] == 'rebuild'
    
    def test_get_snapshots_invalid_operation(self, client):
        """测试无效的操作类型"""
        response = client.get('/api/stats/snapshots?operation=invalid')
        
        assert response.status_code == 400
        data = response.get_json()
        
        assert 'error' in data
        assert 'Invalid operation' in data['error']
    
    def test_get_snapshot_by_id(self, client, app):
        """测试按ID获取快照"""
        snapshot_id = None
        with app.app_context():
            snapshot = IndexStatsSnapshot(
                total_documents=100,
                total_terms=500,
                total_index_entries=1000,
                trigger_operation=TriggerOperation.BATCH_IMPORT,
                last_rebuild_status='completed',
                last_rebuild_documents_indexed=100
            )
            snapshot.set_trigger_details({
                'status': 'success',
                'total': 10,
                'success_count': 10
            })
            db.session.add(snapshot)
            db.session.commit()
            snapshot_id = snapshot.id
        
        response = client.get(f'/api/stats/snapshots/{snapshot_id}')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['id'] == snapshot_id
        assert data['total_documents'] == 100
        assert data['total_terms'] == 500
        assert data['total_index_entries'] == 1000
        assert data['trigger']['operation'] == 'batch_import'
        assert data['trigger']['details']['status'] == 'success'
        assert data['last_rebuild']['status'] == 'completed'
    
    def test_get_snapshot_by_id_not_found(self, client):
        """测试获取不存在的快照"""
        response = client.get('/api/stats/snapshots/999999')
        
        assert response.status_code == 404
        data = response.get_json()
        
        assert 'error' in data
        assert 'Snapshot not found' in data['error']


class TestStatsAPIExtension:
    """测试 /api/stats 接口扩展"""
    
    def test_get_stats_empty_database(self, client):
        """测试空数据库时 /api/stats 返回 latest_snapshot 和 last_rebuild 为 null"""
        response = client.get('/api/stats')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['total_documents'] == 0
        assert data['total_terms'] == 0
        assert data['total_index_entries'] == 0
        
        assert 'latest_snapshot' in data
        assert data['latest_snapshot'] is None
        
        assert 'last_rebuild' in data
        assert data['last_rebuild'] is None
        
        assert 'field_weights' in data
        assert 'recent_jobs' in data
    
    def test_get_stats_with_snapshot(self, client, app):
        """测试有快照时 /api/stats 返回 latest_snapshot"""
        with app.app_context():
            doc = SearchDocument(
                title='Test Document',
                content='This is a test document.',
                doc_type='test',
                tags='test'
            )
            db.session.add(doc)
            db.session.commit()
        
        response = client.post('/api/index/rebuild')
        assert response.status_code == 200
        
        response = client.get('/api/stats')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['total_documents'] == 1
        assert data['total_terms'] > 0
        assert data['total_index_entries'] > 0
        
        assert data['latest_snapshot'] is not None
        assert data['latest_snapshot']['total_documents'] == 1
        assert data['latest_snapshot']['trigger']['operation'] == 'rebuild'
        
        assert data['last_rebuild'] is not None
        assert data['last_rebuild']['status'] == 'completed'
        assert data['last_rebuild']['job_id'] is not None
    
    def test_get_stats_without_rebuild(self, client, app):
        """测试有快照但无 rebuild 时的情况（通过删除文档触发快照）"""
        doc_id = None
        with app.app_context():
            doc = SearchDocument(
                title='To Be Deleted',
                content='This document will be deleted.',
                doc_type='test',
                tags='delete'
            )
            db.session.add(doc)
            db.session.commit()
            doc_id = doc.id
            
            from app.services.indexer import default_indexer
            default_indexer.index_document(doc)
        
        response = client.delete(f'/api/documents/{doc_id}')
        assert response.status_code == 200
        
        response = client.get('/api/stats')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['latest_snapshot'] is not None
        assert data['latest_snapshot']['trigger']['operation'] == 'delete'
        assert data['latest_snapshot']['total_documents'] == 0
    
    def test_stats_backward_compatibility(self, client):
        """测试 /api/stats 接口向后兼容性 - 原有字段应该保持不变"""
        response = client.get('/api/stats')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert 'total_documents' in data
        assert 'total_terms' in data
        assert 'total_index_entries' in data
        assert 'pending_jobs' in data
        assert 'running_jobs' in data
        assert 'field_weights' in data
        assert 'recent_jobs' in data
        
        assert 'title' in data['field_weights']
        assert 'content' in data['field_weights']
        
        assert isinstance(data['total_documents'], int)
        assert isinstance(data['total_terms'], int)
        assert isinstance(data['total_index_entries'], int)
        assert isinstance(data['pending_jobs'], int)
        assert isinstance(data['running_jobs'], int)
        assert isinstance(data['recent_jobs'], list)


class TestSnapshotTriggerIntegration:
    """测试快照触发集成"""
    
    def test_snapshot_after_rebuild(self, client, app):
        """测试重建索引后触发快照"""
        with app.app_context():
            doc = SearchDocument(
                title='Test Document',
                content='This is a test document for rebuild.',
                doc_type='test',
                tags='test'
            )
            db.session.add(doc)
            db.session.commit()
        
        response = client.post('/api/index/rebuild')
        
        assert response.status_code == 200
        
        with app.app_context():
            snapshots = IndexStatsSnapshot.get_snapshots_by_operation(TriggerOperation.REBUILD, limit=5)
            
            assert len(snapshots) == 1
            snapshot = snapshots[0]
            
            assert snapshot.trigger_operation == 'rebuild'
            assert snapshot.total_documents == 1
            assert snapshot.total_terms > 0
            assert snapshot.total_index_entries > 0
    
    def test_snapshot_after_batch_create(self, client):
        """测试批量创建文档后触发快照"""
        docs_data = {
            'documents': [
                {
                    'title': 'Batch Document 1',
                    'content': 'This is batch document 1.',
                    'tags': ['batch']
                },
                {
                    'title': 'Batch Document 2',
                    'content': 'This is batch document 2.',
                    'tags': ['batch']
                }
            ]
        }
        
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(docs_data),
            content_type='application/json'
        )
        
        assert response.status_code == 201
        
        response = client.get('/api/stats/snapshots?operation=batch_create')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['total'] == 1
        snapshot = data['snapshots'][0]
        
        assert snapshot['trigger']['operation'] == 'batch_create'
        assert snapshot['trigger']['details']['total'] == 2
        assert snapshot['trigger']['details']['success_count'] == 2
    
    def test_snapshot_after_import(self, client, app):
        """测试导入文档后触发快照"""
        import_data = {
            'documents': [
                {
                    'title': 'Import Document 1',
                    'content': 'This is imported document 1.',
                    'tags': ['import']
                },
                {
                    'title': 'Import Document 2',
                    'content': 'This is imported document 2.',
                    'tags': ['import']
                }
            ]
        }
        
        response = client.post(
            '/api/documents/import',
            data=json.dumps(import_data),
            content_type='application/json'
        )
        
        assert response.status_code == 201
        
        response = client.get('/api/stats/snapshots?operation=batch_import')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['total'] == 1
        snapshot = data['snapshots'][0]
        
        assert snapshot['trigger']['operation'] == 'batch_import'
        assert snapshot['trigger']['details']['total'] == 2
        assert snapshot['trigger']['details']['created_count'] == 2
    
    def test_snapshot_after_delete(self, client, app):
        """测试删除文档后触发快照"""
        doc_id = None
        with app.app_context():
            doc = SearchDocument(
                title='To Be Deleted',
                content='This document will be deleted.',
                doc_type='test',
                tags='delete'
            )
            db.session.add(doc)
            db.session.commit()
            doc_id = doc.id
            
            default_indexer.index_document(doc)
        
        response = client.delete(f'/api/documents/{doc_id}')
        
        assert response.status_code == 200
        
        response = client.get('/api/stats/snapshots?operation=delete')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['total'] == 1
        snapshot = data['snapshots'][0]
        
        assert snapshot['trigger']['operation'] == 'delete'
        assert snapshot['trigger']['details']['document_id'] == doc_id
    
    def test_import_with_rebuild_triggers_rebuild_snapshot(self, client, app):
        """测试导入后重建索引只触发重建快照"""
        import_data = {
            'documents': [
                {
                    'title': 'Import with Rebuild',
                    'content': 'This document will trigger rebuild after import.',
                    'tags': ['import', 'rebuild']
                }
            ],
            'rebuild_index_after': True
        }
        
        response = client.post(
            '/api/documents/import',
            data=json.dumps(import_data),
            content_type='application/json'
        )
        
        assert response.status_code == 201
        
        response = client.get('/api/stats/snapshots')
        
        assert response.status_code == 200
        data = response.get_json()
        
        operations = [s['trigger']['operation'] for s in data['snapshots']]
        
        assert 'rebuild' in operations
        assert 'batch_import' not in operations
