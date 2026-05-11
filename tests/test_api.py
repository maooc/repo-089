import pytest
import json
from app import db
from app.models import SearchDocument


class TestDocumentAPI:
    """测试文档 API"""
    
    def test_create_document(self, client):
        """测试创建文档"""
        # 准备测试数据
        doc_data = {
            'title': 'Python 编程入门',
            'content': 'Python 是一种简单易学的编程语言。',
            'doc_type': 'tutorial',
            'tags': ['python', 'programming']
        }
        
        # 发送 POST 请求
        response = client.post(
            '/api/documents',
            data=json.dumps(doc_data),
            content_type='application/json'
        )
        
        # 检查响应
        assert response.status_code == 201
        data = response.get_json()
        
        assert data['message'] == 'Document created and indexed successfully'
        assert 'document_id' in data
        assert 'index_result' in data
        assert data['index_result']['status'] == 'success'
    
    def test_create_document_missing_fields(self, client):
        """测试创建文档时缺少必填字段"""
        # 缺少 title
        doc_data = {
            'content': 'Python 是一种简单易学的编程语言。'
        }
        
        response = client.post(
            '/api/documents',
            data=json.dumps(doc_data),
            content_type='application/json'
        )
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data
        
        # 缺少 content
        doc_data = {
            'title': 'Python 编程入门'
        }
        
        response = client.post(
            '/api/documents',
            data=json.dumps(doc_data),
            content_type='application/json'
        )
        
        assert response.status_code == 400
    
    def test_get_document(self, client, app):
        """测试获取单个文档"""
        with app.app_context():
            # 先创建一个文档
            doc = SearchDocument(
                title='Test Document',
                content='This is a test document.',
                doc_type='test',
                tags='test,example'
            )
            db.session.add(doc)
            db.session.commit()
            doc_id = doc.id
        
        # 发送 GET 请求
        response = client.get(f'/api/documents/{doc_id}')
        
        # 检查响应
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['id'] == doc_id
        assert data['title'] == 'Test Document'
        assert data['content'] == 'This is a test document.'
        assert data['doc_type'] == 'test'
        assert 'test' in data['tags']
        assert 'example' in data['tags']
    
    def test_get_nonexistent_document(self, client):
        """测试获取不存在的文档"""
        response = client.get('/api/documents/999999')
        
        assert response.status_code == 404
        data = response.get_json()
        assert 'error' in data
    
    def test_update_document(self, client, app):
        """测试更新文档"""
        with app.app_context():
            # 先创建一个文档
            doc = SearchDocument(
                title='Original Title',
                content='Original content.',
                doc_type='test',
                tags='original'
            )
            db.session.add(doc)
            db.session.commit()
            doc_id = doc.id
        
        # 更新文档
        update_data = {
            'title': 'Updated Title',
            'content': 'Updated content with more information.',
            'doc_type': 'updated',
            'tags': ['updated', 'modified']
        }
        
        response = client.put(
            f'/api/documents/{doc_id}',
            data=json.dumps(update_data),
            content_type='application/json'
        )
        
        # 检查响应
        assert response.status_code == 200
        data = response.get_json()
        assert data['message'] == 'Document updated successfully'
        
        # 验证更新
        response = client.get(f'/api/documents/{doc_id}')
        doc_data = response.get_json()
        
        assert doc_data['title'] == 'Updated Title'
        assert doc_data['content'] == 'Updated content with more information.'
        assert doc_data['doc_type'] == 'updated'
        assert 'updated' in doc_data['tags']
        assert 'modified' in doc_data['tags']
    
    def test_delete_document(self, client, app):
        """测试删除文档"""
        with app.app_context():
            # 先创建一个文档
            doc = SearchDocument(
                title='To Be Deleted',
                content='This document will be deleted.',
                doc_type='test',
                tags='delete'
            )
            db.session.add(doc)
            db.session.commit()
            doc_id = doc.id
        
        # 确认文档存在
        response = client.get(f'/api/documents/{doc_id}')
        assert response.status_code == 200
        
        # 发送 DELETE 请求
        response = client.delete(f'/api/documents/{doc_id}')
        
        # 检查响应
        assert response.status_code == 200
        data = response.get_json()
        assert data['message'] == 'Document deleted successfully'
        
        # 确认文档已删除
        response = client.get(f'/api/documents/{doc_id}')
        assert response.status_code == 404


class TestSearchAPI:
    """测试搜索 API"""
    
    def test_basic_search(self, client, app):
        """测试基本搜索"""
        with app.app_context():
            # 创建测试文档
            docs = [
                SearchDocument(
                    title='Python 编程入门',
                    content='Python 是一种简单易学的编程语言。',
                    doc_type='tutorial',
                    tags='python,programming'
                ),
                SearchDocument(
                    title='数据科学实践',
                    content='数据科学是一门跨学科的领域。',
                    doc_type='guide',
                    tags='data-science'
                )
            ]
            
            for doc in docs:
                db.session.add(doc)
            
            db.session.commit()
            
            # 索引文档
            from app.services.indexer import default_indexer
            for doc in docs:
                default_indexer.index_document(doc)
        
        # 搜索 'python'
        response = client.get('/api/search?q=python')
        
        # 检查响应
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['query'] == 'python'
        assert data['total'] == 1
        assert len(data['results']) == 1
        
        # 检查结果格式
        result = data['results'][0]
        assert 'document_id' in result
        assert 'title' in result
        assert 'summary' in result
        assert 'matching_fields' in result
        assert 'score' in result
    
    def test_search_with_filters(self, client, app):
        """测试带过滤条件的搜索"""
        with app.app_context():
            # 创建测试文档
            docs = [
                SearchDocument(
                    title='Python 编程入门',
                    content='Python 是一种简单易学的编程语言。',
                    doc_type='tutorial',
                    tags='python,programming'
                ),
                SearchDocument(
                    title='Python 数据科学',
                    content='数据科学是一门跨学科的领域。',
                    doc_type='guide',
                    tags='python,data-science'
                )
            ]
            
            for doc in docs:
                db.session.add(doc)
            
            db.session.commit()
            
            # 索引文档
            from app.services.indexer import default_indexer
            for doc in docs:
                default_indexer.index_document(doc)
        
        # 搜索 'python' 并按 doc_type='tutorial' 过滤
        response = client.get('/api/search?q=python&doc_type=tutorial')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['total'] == 1
        assert data['doc_type_filter'] == 'tutorial'
        
        # 搜索 'python' 并按 tags='data-science' 过滤
        response = client.get('/api/search?q=python&tags=data-science')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['total'] == 1
        assert 'data-science' in data['tags_filter']
    
    def test_search_pagination(self, client, app):
        """测试搜索分页"""
        with app.app_context():
            # 创建多个测试文档
            docs = []
            for i in range(5):
                doc = SearchDocument(
                    title=f'Python Document {i}',
                    content=f'This is Python document number {i}. Python is great.',
                    doc_type='test',
                    tags=f'python,test{i}'
                )
                docs.append(doc)
                db.session.add(doc)
            
            db.session.commit()
            
            # 索引文档
            from app.services.indexer import default_indexer
            for doc in docs:
                default_indexer.index_document(doc)
        
        # 搜索 'python'，获取第1页
        response = client.get('/api/search?q=python&limit=2&offset=0')
        
        assert response.status_code == 200
        data1 = response.get_json()
        
        assert data1['total'] == 5
        assert data1['limit'] == 2
        assert data1['offset'] == 0
        assert len(data1['results']) == 2
        
        # 搜索 'python'，获取第2页
        response = client.get('/api/search?q=python&limit=2&offset=2')
        
        assert response.status_code == 200
        data2 = response.get_json()
        
        assert data2['offset'] == 2
        assert len(data2['results']) == 2
        
        # 两页结果应该不同
        doc_ids1 = [r['document_id'] for r in data1['results']]
        doc_ids2 = [r['document_id'] for r in data2['results']]
        
        assert len(set(doc_ids1) & set(doc_ids2)) == 0
    
    def test_search_no_query(self, client):
        """测试缺少搜索关键词"""
        response = client.get('/api/search')
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data


class TestIndexAPI:
    """测试索引 API"""
    
    def test_rebuild_index(self, client, app):
        """测试重建索引"""
        with app.app_context():
            # 创建测试文档
            docs = [
                SearchDocument(
                    title='Python 编程入门',
                    content='Python 是一种简单易学的编程语言。',
                    doc_type='tutorial',
                    tags='python,programming'
                )
            ]
            
            for doc in docs:
                db.session.add(doc)
            
            db.session.commit()
        
        # 发送 POST 请求重建索引
        response = client.post('/api/index/rebuild')
        
        # 检查响应
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['status'] == 'success'
        assert data['documents_indexed'] == 1
        assert data['total_terms'] > 0
        assert 'start_time' in data
        assert 'end_time' in data


class TestStatsAPI:
    """测试统计信息 API"""
    
    def test_get_stats(self, client, app):
        """测试获取统计信息"""
        with app.app_context():
            # 创建测试文档
            docs = [
                SearchDocument(
                    title='Python 编程入门',
                    content='Python 是一种简单易学的编程语言。',
                    doc_type='tutorial',
                    tags='python,programming'
                ),
                SearchDocument(
                    title='数据科学实践',
                    content='数据科学是一门跨学科的领域。',
                    doc_type='guide',
                    tags='data-science'
                )
            ]
            
            for doc in docs:
                db.session.add(doc)
            
            db.session.commit()
            
            # 索引文档
            from app.services.indexer import default_indexer
            for doc in docs:
                default_indexer.index_document(doc)
        
        # 发送 GET 请求获取统计信息
        response = client.get('/api/stats')
        
        # 检查响应
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['total_documents'] == 2
        assert data['total_terms'] > 0
        assert data['total_index_entries'] > 0
        assert 'field_weights' in data
        assert 'recent_jobs' in data


class TestListDocumentsAPI:
    """测试列出文档 API"""
    
    def test_list_documents(self, client, app):
        """测试列出所有文档"""
        with app.app_context():
            # 创建测试文档
            docs = [
                SearchDocument(
                    title=f'Document {i}',
                    content=f'Content for document {i}.',
                    doc_type='test',
                    tags=f'tag{i}'
                )
                for i in range(3)
            ]
            
            for doc in docs:
                db.session.add(doc)
            
            db.session.commit()
        
        # 发送 GET 请求
        response = client.get('/api/documents')
        
        # 检查响应
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['total'] == 3
        assert len(data['documents']) == 3
        
        # 检查文档顺序（应该按创建时间倒序）
        titles = [doc['title'] for doc in data['documents']]
        # 最新创建的文档应该在前面
        assert 'Document 2' in titles
        assert 'Document 1' in titles
        assert 'Document 0' in titles


class TestHealthAPI:
    """测试健康检查 API"""
    
    def test_health_check(self, client):
        """测试健康检查"""
        response = client.get('/api/health')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['status'] == 'healthy'
        assert 'timestamp' in data


class TestBatchDocumentAPI:
    """测试批量文档 API"""
    
    def test_create_documents_batch_success(self, client):
        """测试批量创建文档 - 全部成功"""
        docs_data = {
            'documents': [
                {
                    'title': '批量文档 1',
                    'content': '这是批量创建的第一个文档。',
                    'doc_type': 'batch',
                    'tags': ['batch', 'test1']
                },
                {
                    'title': '批量文档 2',
                    'content': '这是批量创建的第二个文档。',
                    'doc_type': 'batch',
                    'tags': ['batch', 'test2']
                },
                {
                    'title': '批量文档 3',
                    'content': '这是批量创建的第三个文档。',
                    'doc_type': 'batch',
                    'tags': ['batch', 'test3']
                }
            ]
        }
        
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(docs_data),
            content_type='application/json'
        )
        
        assert response.status_code == 201
        data = response.get_json()
        
        assert data['status'] == 'success'
        assert data['total'] == 3
        assert data['success_count'] == 3
        assert data['failed_count'] == 0
        assert len(data['results']) == 3
        
        for result in data['results']:
            assert result['status'] == 'success'
            assert 'document_id' in result
            assert 'index_result' in result
            assert result['index_result']['status'] == 'success'
    
    def test_create_documents_batch_validation_errors(self, client):
        """测试批量创建文档 - 验证错误"""
        docs_data = {
            'documents': [
                {
                    'title': '有效文档',
                    'content': '这是一个有效的文档。'
                },
                {
                    'title': '',
                    'content': '标题为空的文档。'
                },
                {
                    'title': '缺少内容的文档'
                },
                {
                    'title': 'tags 格式错误',
                    'content': 'tags 不是数组。',
                    'tags': 'not-an-array'
                }
            ]
        }
        
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(docs_data),
            content_type='application/json'
        )
        
        assert response.status_code == 400
        data = response.get_json()
        
        assert data['status'] == 'validation_failed'
        assert data['total'] == 4
        assert data['success_count'] == 0
        assert data['failed_count'] == 3
        assert 'validation_errors' in data
        assert len(data['validation_errors']) == 3
        
        errors = data['validation_errors']
        assert any(e['index'] == 1 for e in errors)
        assert any(e['index'] == 2 for e in errors)
        assert any(e['index'] == 3 for e in errors)
    
    def test_create_documents_batch_empty_list(self, client):
        """测试批量创建文档 - 空列表"""
        docs_data = {
            'documents': []
        }
        
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(docs_data),
            content_type='application/json'
        )
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data
        assert 'empty' in data['error'].lower()
    
    def test_create_documents_batch_missing_documents_field(self, client):
        """测试批量创建文档 - 缺少 documents 字段"""
        docs_data = {
            'other_field': 'value'
        }
        
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(docs_data),
            content_type='application/json'
        )
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data
        assert 'documents' in data['error']
    
    def test_create_documents_batch_invalid_documents_type(self, client):
        """测试批量创建文档 - documents 不是数组"""
        docs_data = {
            'documents': 'not-an-array'
        }
        
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(docs_data),
            content_type='application/json'
        )
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data
        assert 'array' in data['error'].lower()
    
    def test_create_documents_batch_invalid_element_type(self, client):
        """测试批量创建文档 - 数组元素不是对象"""
        docs_data = {
            'documents': [
                {
                    'title': '有效文档',
                    'content': '这是有效的。'
                },
                'not-an-object',
                123
            ]
        }
        
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(docs_data),
            content_type='application/json'
        )
        
        assert response.status_code == 400
        data = response.get_json()
        
        assert data['status'] == 'validation_failed'
        assert data['failed_count'] == 2
        assert len(data['validation_errors']) == 2
        
        errors = data['validation_errors']
        assert any(e['index'] == 1 for e in errors)
        assert any(e['index'] == 2 for e in errors)
    
    def test_create_documents_batch_search_after_create(self, client, app):
        """测试批量创建文档后可以搜索到"""
        docs_data = {
            'documents': [
                {
                    'title': 'Python 批量测试',
                    'content': '这是关于 Python 的批量测试文档。',
                    'doc_type': 'test',
                    'tags': ['python', 'batch']
                },
                {
                    'title': 'JavaScript 批量测试',
                    'content': '这是关于 JavaScript 的批量测试文档。',
                    'doc_type': 'test',
                    'tags': ['javascript', 'batch']
                }
            ]
        }
        
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(docs_data),
            content_type='application/json'
        )
        
        assert response.status_code == 201
        
        # 搜索 Python
        search_response = client.get('/api/search?q=python')
        assert search_response.status_code == 200
        search_data = search_response.get_json()
        
        assert search_data['total'] == 1
        assert len(search_data['results']) == 1
        assert 'Python' in search_data['results'][0]['title']
        
        # 搜索 JavaScript
        search_response = client.get('/api/search?q=javascript')
        assert search_response.status_code == 200
        search_data = search_response.get_json()
        
        assert search_data['total'] == 1
        assert len(search_data['results']) == 1
        assert 'JavaScript' in search_data['results'][0]['title']
    
    def test_create_documents_batch_result_order(self, client):
        """测试批量创建文档的结果顺序与输入一致"""
        docs_data = {
            'documents': [
                {
                    'title': '文档 A',
                    'content': '第一个文档。'
                },
                {
                    'title': '文档 B',
                    'content': '第二个文档。'
                },
                {
                    'title': '文档 C',
                    'content': '第三个文档。'
                }
            ]
        }
        
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(docs_data),
            content_type='application/json'
        )
        
        assert response.status_code == 201
        data = response.get_json()
        
        # 结果应该按输入顺序排列（通过 index 字段）
        for i, result in enumerate(data['results']):
            assert result['index'] == i
    
    def test_create_documents_batch_partial_index_failure_returns_207(self, client, app, monkeypatch):
        """测试部分索引失败时返回 207 Multi-Status 和逐条结果"""
        from app.services.indexer import SimpleIndexer
        
        original_index_document = SimpleIndexer.index_document
        
        def mock_index_document(self, document):
            if '失败' in document.title:
                return {
                    'document_id': document.id,
                    'title_tokens': 0,
                    'content_tokens': 0,
                    'terms_added': 0,
                    'status': 'failed',
                    'error': 'Simulated indexing failure for test'
                }
            return original_index_document(self, document)
        
        monkeypatch.setattr(SimpleIndexer, 'index_document', mock_index_document)
        
        docs_data = {
            'documents': [
                {
                    'title': '成功文档 1',
                    'content': '这个文档会成功索引。',
                    'doc_type': 'test',
                    'tags': ['success']
                },
                {
                    'title': '失败文档',
                    'content': '这个文档会在索引阶段失败。',
                    'doc_type': 'test',
                    'tags': ['fail']
                },
                {
                    'title': '成功文档 2',
                    'content': '这个文档也会成功索引。',
                    'doc_type': 'test',
                    'tags': ['success']
                }
            ]
        }
        
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(docs_data),
            content_type='application/json'
        )
        
        assert response.status_code == 207
        data = response.get_json()
        
        assert data['status'] == 'partial'
        assert data['total'] == 3
        assert data['success_count'] == 2
        assert data['failed_count'] == 1
        assert len(data['results']) == 3
        
        results = data['results']
        
        assert results[0]['index'] == 0
        assert results[0]['status'] == 'success'
        assert results[0]['document_id'] is not None
        assert 'index_result' in results[0]
        assert results[0]['index_result']['status'] == 'success'
        
        assert results[1]['index'] == 1
        assert results[1]['status'] == 'failed'
        assert results[1]['document_id'] is None
        assert 'error' in results[1]
        assert 'Simulated indexing failure' in results[1]['error']
        
        assert results[2]['index'] == 2
        assert results[2]['status'] == 'success'
        assert results[2]['document_id'] is not None
        assert 'index_result' in results[2]
        assert results[2]['index_result']['status'] == 'success'
    
    def test_create_documents_batch_all_index_failure_returns_500(self, client, app, monkeypatch):
        """测试全部索引失败时返回 500"""
        from app.services.indexer import SimpleIndexer
        
        def mock_index_document(self, document):
            return {
                'document_id': document.id,
                'title_tokens': 0,
                'content_tokens': 0,
                'terms_added': 0,
                'status': 'failed',
                'error': 'Simulated total failure for test'
            }
        
        monkeypatch.setattr(SimpleIndexer, 'index_document', mock_index_document)
        
        docs_data = {
            'documents': [
                {
                    'title': '文档 1',
                    'content': '内容 1'
                },
                {
                    'title': '文档 2',
                    'content': '内容 2'
                }
            ]
        }
        
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(docs_data),
            content_type='application/json'
        )
        
        assert response.status_code == 500
        data = response.get_json()
        
        assert data['status'] == 'failed'
        assert data['total'] == 2
        assert data['success_count'] == 0
        assert data['failed_count'] == 2
        
        for result in data['results']:
            assert result['status'] == 'failed'
            assert 'error' in result
    
    def test_create_documents_batch_partial_failure_searchable(self, client, app, monkeypatch):
        """测试部分失败后，成功的文档应该可以被搜索到"""
        from app.services.indexer import SimpleIndexer
        
        original_index_document = SimpleIndexer.index_document
        
        def mock_index_document(self, document):
            if '失败' in document.title:
                return {
                    'document_id': document.id,
                    'title_tokens': 0,
                    'content_tokens': 0,
                    'terms_added': 0,
                    'status': 'failed',
                    'error': 'Simulated indexing failure'
                }
            return original_index_document(self, document)
        
        monkeypatch.setattr(SimpleIndexer, 'index_document', mock_index_document)
        
        docs_data = {
            'documents': [
                {
                    'title': 'Python 成功文档',
                    'content': '这是关于 Python 的文档，会成功索引。',
                    'tags': ['python']
                },
                {
                    'title': '失败文档',
                    'content': '这个会失败。',
                    'tags': ['fail']
                },
                {
                    'title': 'JavaScript 成功文档',
                    'content': '这是关于 JavaScript 的文档，会成功索引。',
                    'tags': ['javascript']
                }
            ]
        }
        
        response = client.post(
            '/api/documents/batch',
            data=json.dumps(docs_data),
            content_type='application/json'
        )
        
        assert response.status_code == 207
        
        search_response = client.get('/api/search?q=python')
        assert search_response.status_code == 200
        search_data = search_response.get_json()
        assert search_data['total'] == 1
        assert 'Python' in search_data['results'][0]['title']
        
        search_response = client.get('/api/search?q=javascript')
        assert search_response.status_code == 200
        search_data = search_response.get_json()
        assert search_data['total'] == 1
        assert 'JavaScript' in search_data['results'][0]['title']


class TestExportAPI:
    """测试导出文档 API"""
    
    def test_export_all_documents(self, client, app):
        """测试导出所有文档"""
        with app.app_context():
            docs = [
                SearchDocument(
                    title='导出文档 1',
                    content='这是第一个导出文档的内容。',
                    doc_type='test',
                    tags='export,test1'
                ),
                SearchDocument(
                    title='导出文档 2',
                    content='这是第二个导出文档的内容。',
                    doc_type='test',
                    tags='export,test2'
                )
            ]
            
            for doc in docs:
                db.session.add(doc)
            db.session.commit()
            
            from app.services.indexer import default_indexer
            for doc in docs:
                default_indexer.index_document(doc)
        
        response = client.get('/api/documents/export')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['total'] == 2
        assert len(data['documents']) == 2
        
        titles = [doc['title'] for doc in data['documents']]
        assert '导出文档 1' in titles
        assert '导出文档 2' in titles
    
    def test_export_specific_documents(self, client, app):
        """测试导出指定ID的文档"""
        doc_ids = []
        with app.app_context():
            docs = [
                SearchDocument(
                    title=f'导出文档 {i}',
                    content=f'这是第 {i} 个导出文档的内容。',
                    doc_type='test',
                    tags=f'export,test{i}'
                )
                for i in range(5)
            ]
            
            for doc in docs:
                db.session.add(doc)
            db.session.commit()
            
            doc_ids = [doc.id for doc in docs]
            
            from app.services.indexer import default_indexer
            for doc in docs:
                default_indexer.index_document(doc)
        
        export_ids = [doc_ids[1], doc_ids[3]]
        response = client.get(f'/api/documents/export?document_ids={export_ids[0]},{export_ids[1]}')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['total'] == 2
        assert len(data['documents']) == 2
    
    def test_export_with_metadata(self, client, app):
        """测试导出包含元数据"""
        with app.app_context():
            doc = SearchDocument(
                title='元数据测试文档',
                content='测试导出元数据的文档。',
                doc_type='test',
                tags='metadata'
            )
            db.session.add(doc)
            db.session.commit()
            
            from app.services.indexer import default_indexer
            default_indexer.index_document(doc)
        
        response = client.get('/api/documents/export?include_metadata=true')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['total'] == 1
        assert len(data['documents']) == 1
        
        doc_data = data['documents'][0]
        assert 'created_at' in doc_data
        assert 'updated_at' in doc_data
        assert doc_data['created_at'] is not None
    
    def test_export_without_metadata(self, client, app):
        """测试导出不包含元数据"""
        with app.app_context():
            doc = SearchDocument(
                title='无元数据测试文档',
                content='测试不导出元数据的文档。',
                doc_type='test',
                tags='no-metadata'
            )
            db.session.add(doc)
            db.session.commit()
            
            from app.services.indexer import default_indexer
            default_indexer.index_document(doc)
        
        response = client.get('/api/documents/export?include_metadata=false')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['total'] == 1
        assert len(data['documents']) == 1
        
        doc_data = data['documents'][0]
        assert 'created_at' not in doc_data
        assert 'updated_at' not in doc_data
    
    def test_export_empty_database(self, client):
        """测试导出空数据库"""
        response = client.get('/api/documents/export')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['total'] == 0
        assert data['documents'] == []
    
    def test_export_invalid_document_ids(self, client):
        """测试导出无效的文档ID格式"""
        response = client.get('/api/documents/export?document_ids=not,valid,ids')
        
        assert response.status_code == 400
        data = response.get_json()
        
        assert 'error' in data
        assert 'Invalid document_ids' in data['error']


class TestImportAPI:
    """测试导入文档 API"""
    
    def test_import_documents_success(self, client):
        """测试导入文档 - 全部成功"""
        import_data = {
            'documents': [
                {
                    'title': '导入文档 1',
                    'content': '这是第一个导入的文档。',
                    'doc_type': 'imported',
                    'tags': ['import', 'test1']
                },
                {
                    'title': '导入文档 2',
                    'content': '这是第二个导入的文档。',
                    'doc_type': 'imported',
                    'tags': ['import', 'test2']
                },
                {
                    'title': '导入文档 3',
                    'content': '这是第三个导入的文档。',
                    'doc_type': 'imported',
                    'tags': ['import', 'test3']
                }
            ]
        }
        
        response = client.post(
            '/api/documents/import',
            data=json.dumps(import_data),
            content_type='application/json'
        )
        
        assert response.status_code == 201
        data = response.get_json()
        
        assert data['status'] == 'success'
        assert data['total'] == 3
        assert data['success_count'] == 3
        assert data['failed_count'] == 0
        assert data['created_count'] == 3
        assert data['updated_count'] == 0
        assert len(data['results']) == 3
        
        for result in data['results']:
            assert result['status'] == 'success'
            assert 'document_id' in result
            assert 'index_result' in result
            assert result['index_result']['status'] == 'success'
            assert result['operation'] == 'create'
    
    def test_import_documents_validation_errors(self, client):
        """测试导入文档 - 验证错误（逐条校验后继续导入合法文档）"""
        import_data = {
            'documents': [
                {
                    'title': '有效文档',
                    'content': '这是一个有效的文档。'
                },
                {
                    'title': '',
                    'content': '标题为空的文档。'
                },
                {
                    'title': '缺少内容的文档'
                },
                {
                    'title': 'tags 格式错误',
                    'content': 'tags 不是数组。',
                    'tags': 'not-an-array'
                }
            ]
        }
        
        response = client.post(
            '/api/documents/import',
            data=json.dumps(import_data),
            content_type='application/json'
        )
        
        assert response.status_code == 207
        data = response.get_json()
        
        assert data['status'] == 'partial'
        assert data['total'] == 4
        assert data['success_count'] == 1
        assert data['failed_count'] == 3
        assert data['created_count'] == 1
        assert data['updated_count'] == 0
        
        assert len(data['results']) == 4
        
        results = data['results']
        
        assert results[0]['index'] == 0
        assert results[0]['status'] == 'success'
        assert results[0]['document_id'] is not None
        assert results[0]['operation'] == 'create'
        
        assert results[1]['index'] == 1
        assert results[1]['status'] == 'failed'
        assert results[1]['document_id'] is None
        assert 'error' in results[1]
        assert 'Title' in results[1]['error']
        
        assert results[2]['index'] == 2
        assert results[2]['status'] == 'failed'
        assert results[2]['document_id'] is None
        assert 'error' in results[2]
        assert 'Content' in results[2]['error']
        
        assert results[3]['index'] == 3
        assert results[3]['status'] == 'failed'
        assert results[3]['document_id'] is None
        assert 'error' in results[3]
        assert 'Tags' in results[3]['error']
    
    def test_import_documents_all_validation_errors(self, client):
        """测试导入文档 - 全部都是验证错误"""
        import_data = {
            'documents': [
                {
                    'title': '',
                    'content': '标题为空的文档 1。'
                },
                {
                    'title': '缺少内容的文档'
                },
                {
                    'title': '',
                    'content': '标题为空的文档 2。'
                }
            ]
        }
        
        response = client.post(
            '/api/documents/import',
            data=json.dumps(import_data),
            content_type='application/json'
        )
        
        assert response.status_code == 500
        data = response.get_json()
        
        assert data['status'] == 'failed'
        assert data['total'] == 3
        assert data['success_count'] == 0
        assert data['failed_count'] == 3
        assert data['created_count'] == 0
        assert data['updated_count'] == 0
        
        assert len(data['results']) == 3
        
        for result in data['results']:
            assert result['status'] == 'failed'
            assert result['document_id'] is None
            assert 'error' in result
    
    def test_import_documents_empty_list(self, client):
        """测试导入文档 - 空列表"""
        import_data = {
            'documents': []
        }
        
        response = client.post(
            '/api/documents/import',
            data=json.dumps(import_data),
            content_type='application/json'
        )
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data
        assert 'empty' in data['error'].lower()
    
    def test_import_documents_missing_documents_field(self, client):
        """测试导入文档 - 缺少 documents 字段"""
        import_data = {
            'other_field': 'value'
        }
        
        response = client.post(
            '/api/documents/import',
            data=json.dumps(import_data),
            content_type='application/json'
        )
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data
        assert 'documents' in data['error']
    
    def test_import_documents_invalid_documents_type(self, client):
        """测试导入文档 - documents 不是数组"""
        import_data = {
            'documents': 'not-an-array'
        }
        
        response = client.post(
            '/api/documents/import',
            data=json.dumps(import_data),
            content_type='application/json'
        )
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data
        assert 'array' in data['error'].lower()
    
    def test_import_documents_search_after_import(self, client, app):
        """测试导入文档后可以搜索到"""
        import_data = {
            'documents': [
                {
                    'title': 'Python 导入测试',
                    'content': '这是关于 Python 的导入测试文档。',
                    'doc_type': 'test',
                    'tags': ['python', 'import']
                },
                {
                    'title': 'JavaScript 导入测试',
                    'content': '这是关于 JavaScript 的导入测试文档。',
                    'doc_type': 'test',
                    'tags': ['javascript', 'import']
                }
            ]
        }
        
        response = client.post(
            '/api/documents/import',
            data=json.dumps(import_data),
            content_type='application/json'
        )
        
        assert response.status_code == 201
        
        search_response = client.get('/api/search?q=python')
        assert search_response.status_code == 200
        search_data = search_response.get_json()
        
        assert search_data['total'] == 1
        assert len(search_data['results']) == 1
        assert 'Python' in search_data['results'][0]['title']
        
        search_response = client.get('/api/search?q=javascript')
        assert search_response.status_code == 200
        search_data = search_response.get_json()
        
        assert search_data['total'] == 1
        assert len(search_data['results']) == 1
        assert 'JavaScript' in search_data['results'][0]['title']
    
    def test_import_documents_result_order(self, client):
        """测试导入文档的结果顺序与输入一致"""
        import_data = {
            'documents': [
                {
                    'title': '文档 A',
                    'content': '第一个文档。'
                },
                {
                    'title': '文档 B',
                    'content': '第二个文档。'
                },
                {
                    'title': '文档 C',
                    'content': '第三个文档。'
                }
            ]
        }
        
        response = client.post(
            '/api/documents/import',
            data=json.dumps(import_data),
            content_type='application/json'
        )
        
        assert response.status_code == 201
        data = response.get_json()
        
        for i, result in enumerate(data['results']):
            assert result['index'] == i
    
    def test_import_with_overwrite_disabled(self, client, app):
        """测试导入时覆盖功能禁用"""
        doc_id = None
        with app.app_context():
            doc = SearchDocument(
                title='原始文档',
                content='这是原始文档的内容。',
                doc_type='original',
                tags='original'
            )
            db.session.add(doc)
            db.session.commit()
            doc_id = doc.id
        
        import_data = {
            'documents': [
                {
                    'id': doc_id,
                    'title': '更新后的文档',
                    'content': '这是更新后的文档内容。',
                    'doc_type': 'updated',
                    'tags': ['updated']
                }
            ],
            'allow_overwrite': False
        }
        
        response = client.post(
            '/api/documents/import',
            data=json.dumps(import_data),
            content_type='application/json'
        )
        
        assert response.status_code == 201
        data = response.get_json()
        
        assert data['status'] == 'success'
        assert data['created_count'] == 1
        assert data['updated_count'] == 0
        
        with app.app_context():
            original_doc = SearchDocument.query.get(doc_id)
            assert original_doc.title == '原始文档'
            assert original_doc.doc_type == 'original'
    
    def test_import_with_overwrite_enabled(self, client, app):
        """测试导入时覆盖功能启用"""
        doc_id = None
        with app.app_context():
            doc = SearchDocument(
                title='原始文档',
                content='这是原始文档的内容。',
                doc_type='original',
                tags='original'
            )
            db.session.add(doc)
            db.session.commit()
            doc_id = doc.id
        
        import_data = {
            'documents': [
                {
                    'id': doc_id,
                    'title': '更新后的文档',
                    'content': '这是更新后的文档内容。',
                    'doc_type': 'updated',
                    'tags': ['updated']
                }
            ],
            'allow_overwrite': True
        }
        
        response = client.post(
            '/api/documents/import',
            data=json.dumps(import_data),
            content_type='application/json'
        )
        
        assert response.status_code == 201
        data = response.get_json()
        
        assert data['status'] == 'success'
        assert data['created_count'] == 0
        assert data['updated_count'] == 1
        
        assert len(data['results']) == 1
        assert data['results'][0]['operation'] == 'update'
        assert data['results'][0]['document_id'] == doc_id
        
        with app.app_context():
            updated_doc = SearchDocument.query.get(doc_id)
            assert updated_doc.title == '更新后的文档'
            assert updated_doc.doc_type == 'updated'
            assert 'updated' in updated_doc.tags.split(',')
    
    def test_import_with_metadata(self, client, app):
        """测试导入包含元数据的文档"""
        import_data = {
            'documents': [
                {
                    'title': '元数据导入文档',
                    'content': '这是导入时包含元数据的文档。',
                    'doc_type': 'metadata-test',
                    'tags': ['metadata'],
                    'created_at': '2023-01-15T10:30:00',
                    'updated_at': '2023-01-20T14:45:00'
                }
            ]
        }
        
        response = client.post(
            '/api/documents/import',
            data=json.dumps(import_data),
            content_type='application/json'
        )
        
        assert response.status_code == 201
        data = response.get_json()
        
        assert data['status'] == 'success'
        assert data['success_count'] == 1
        
        doc_id = data['results'][0]['document_id']
        
        with app.app_context():
            doc = SearchDocument.query.get(doc_id)
            assert doc.created_at is not None
            assert doc.updated_at is not None
    
    def test_import_exceeds_max_count(self, client, app):
        """测试导入超过最大数量限制"""
        too_many_docs = [
            {
                'title': f'文档 {i}',
                'content': f'这是第 {i} 个文档。'
            }
            for i in range(1500)
        ]
        
        import_data = {
            'documents': too_many_docs
        }
        
        response = client.post(
            '/api/documents/import',
            data=json.dumps(import_data),
            content_type='application/json'
        )
        
        assert response.status_code == 400
        data = response.get_json()
        
        assert 'error' in data
        assert 'Maximum import count exceeded' in data['error']
    
    def test_import_partial_index_failure_returns_207(self, client, app, monkeypatch):
        """测试部分索引失败时返回 207 Multi-Status 和逐条结果"""
        from app.services.indexer import SimpleIndexer
        
        original_index_document = SimpleIndexer.index_document
        
        def mock_index_document(self, document):
            if '失败' in document.title:
                return {
                    'document_id': document.id,
                    'title_tokens': 0,
                    'content_tokens': 0,
                    'terms_added': 0,
                    'status': 'failed',
                    'error': 'Simulated indexing failure for test'
                }
            return original_index_document(self, document)
        
        monkeypatch.setattr(SimpleIndexer, 'index_document', mock_index_document)
        
        import_data = {
            'documents': [
                {
                    'title': '成功文档 1',
                    'content': '这个文档会成功索引。',
                    'doc_type': 'test',
                    'tags': ['success']
                },
                {
                    'title': '失败文档',
                    'content': '这个文档会在索引阶段失败。',
                    'doc_type': 'test',
                    'tags': ['fail']
                },
                {
                    'title': '成功文档 2',
                    'content': '这个文档也会成功索引。',
                    'doc_type': 'test',
                    'tags': ['success']
                }
            ]
        }
        
        response = client.post(
            '/api/documents/import',
            data=json.dumps(import_data),
            content_type='application/json'
        )
        
        assert response.status_code == 207
        data = response.get_json()
        
        assert data['status'] == 'partial'
        assert data['total'] == 3
        assert data['success_count'] == 2
        assert data['failed_count'] == 1
        assert len(data['results']) == 3
        
        results = data['results']
        
        assert results[0]['index'] == 0
        assert results[0]['status'] == 'success'
        assert results[0]['document_id'] is not None
        assert 'index_result' in results[0]
        assert results[0]['index_result']['status'] == 'success'
        
        assert results[1]['index'] == 1
        assert results[1]['status'] == 'failed'
        assert results[1]['document_id'] is None
        assert 'error' in results[1]
        assert 'Simulated indexing failure' in results[1]['error']
        
        assert results[2]['index'] == 2
        assert results[2]['status'] == 'success'
        assert results[2]['document_id'] is not None
        assert 'index_result' in results[2]
        assert results[2]['index_result']['status'] == 'success'
    
    def test_import_all_index_failure_returns_500(self, client, app, monkeypatch):
        """测试全部索引失败时返回 500"""
        from app.services.indexer import SimpleIndexer
        
        def mock_index_document(self, document):
            return {
                'document_id': document.id,
                'title_tokens': 0,
                'content_tokens': 0,
                'terms_added': 0,
                'status': 'failed',
                'error': 'Simulated total failure for test'
            }
        
        monkeypatch.setattr(SimpleIndexer, 'index_document', mock_index_document)
        
        import_data = {
            'documents': [
                {
                    'title': '文档 1',
                    'content': '内容 1'
                },
                {
                    'title': '文档 2',
                    'content': '内容 2'
                }
            ]
        }
        
        response = client.post(
            '/api/documents/import',
            data=json.dumps(import_data),
            content_type='application/json'
        )
        
        assert response.status_code == 500
        data = response.get_json()
        
        assert data['status'] == 'failed'
        assert data['total'] == 2
        assert data['success_count'] == 0
        assert data['failed_count'] == 2
        
        for result in data['results']:
            assert result['status'] == 'failed'
            assert 'error' in result
    
    def test_import_partial_failure_searchable(self, client, app, monkeypatch):
        """测试部分失败后，成功的文档应该可以被搜索到"""
        from app.services.indexer import SimpleIndexer
        
        original_index_document = SimpleIndexer.index_document
        
        def mock_index_document(self, document):
            if '失败' in document.title:
                return {
                    'document_id': document.id,
                    'title_tokens': 0,
                    'content_tokens': 0,
                    'terms_added': 0,
                    'status': 'failed',
                    'error': 'Simulated indexing failure'
                }
            return original_index_document(self, document)
        
        monkeypatch.setattr(SimpleIndexer, 'index_document', mock_index_document)
        
        import_data = {
            'documents': [
                {
                    'title': 'Python 成功文档',
                    'content': '这是关于 Python 的文档，会成功索引。',
                    'tags': ['python']
                },
                {
                    'title': '失败文档',
                    'content': '这个会失败。',
                    'tags': ['fail']
                },
                {
                    'title': 'JavaScript 成功文档',
                    'content': '这是关于 JavaScript 的文档，会成功索引。',
                    'tags': ['javascript']
                }
            ]
        }
        
        response = client.post(
            '/api/documents/import',
            data=json.dumps(import_data),
            content_type='application/json'
        )
        
        assert response.status_code == 207
        
        search_response = client.get('/api/search?q=python')
        assert search_response.status_code == 200
        search_data = search_response.get_json()
        assert search_data['total'] == 1
        assert 'Python' in search_data['results'][0]['title']
        
        search_response = client.get('/api/search?q=javascript')
        assert search_response.status_code == 200
        search_data = search_response.get_json()
        assert search_data['total'] == 1
        assert 'JavaScript' in search_data['results'][0]['title']
