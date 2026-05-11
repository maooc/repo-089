from flask import Blueprint, request, jsonify, current_app
from datetime import datetime

from app import db
from app.models import SearchDocument, SearchTerm, InvertedIndex, IndexJob, IndexStatsSnapshot
from app.services.indexer import default_indexer
from app.services.searcher import default_searcher
from app.services.snapshot_service import default_snapshot_service, TriggerOperation

api_bp = Blueprint('api', __name__)


@api_bp.route('/health', methods=['GET'])
def health_check():
    """
    健康检查接口
    """
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat()
    })


@api_bp.route('/documents', methods=['POST'])
def create_document():
    """
    创建或更新文档接口
    
    请求体格式：
    {
        "title": "文档标题",
        "content": "文档正文",
        "doc_type": "文档类型（可选）",
        "tags": ["标签1", "标签2"]（可选）
    }
    """
    data = request.get_json()
    
    if not data or 'title' not in data or 'content' not in data:
        return jsonify({
            'error': 'Title and content are required'
        }), 400
    
    try:
        # 检查是否已存在同名文档（可选，这里使用ID更新）
        # 这里简化处理，每次都是创建新文档
        # 实际应用中可能需要根据业务逻辑判断
        
        document = SearchDocument(
            title=data['title'],
            content=data['content'],
            doc_type=data.get('doc_type'),
            tags=','.join(data['tags']) if data.get('tags') else None
        )
        
        db.session.add(document)
        db.session.flush()  # 获取ID
        
        # 索引文档
        index_result = default_indexer.index_document(document)
        
        if index_result['status'] != 'success':
            db.session.rollback()
            return jsonify({
                'error': f'Failed to index document: {index_result.get("error", "Unknown error")}'
            }), 500
        
        db.session.commit()
        
        return jsonify({
            'message': 'Document created and indexed successfully',
            'document_id': document.id,
            'index_result': index_result
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'error': str(e)
        }), 500


@api_bp.route('/documents/<int:document_id>', methods=['GET'])
def get_document(document_id):
    """
    获取单个文档详情
    """
    try:
        document = SearchDocument.query.get(document_id)
        
        if not document:
            return jsonify({
                'error': 'Document not found'
            }), 404
        
        return jsonify(document.to_dict())
        
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 500


@api_bp.route('/documents/<int:document_id>', methods=['PUT'])
def update_document(document_id):
    """
    更新文档接口
    
    请求体格式：
    {
        "title": "新标题",
        "content": "新正文",
        "doc_type": "新类型",
        "tags": ["新标签1", "新标签2"]
    }
    """
    data = request.get_json()
    
    if not data:
        return jsonify({
            'error': 'No data provided'
        }), 400
    
    try:
        document = SearchDocument.query.get(document_id)
        
        if not document:
            return jsonify({
                'error': 'Document not found'
            }), 404
        
        # 更新文档字段
        if 'title' in data:
            document.title = data['title']
        if 'content' in data:
            document.content = data['content']
        if 'doc_type' in data:
            document.doc_type = data['doc_type']
        if 'tags' in data:
            document.tags = ','.join(data['tags']) if data['tags'] else None
        
        # 更新索引
        update_result = default_indexer.update_index(document)
        
        if update_result['status'] != 'success':
            db.session.rollback()
            return jsonify({
                'error': f'Failed to update index: {update_result.get("error", "Unknown error")}'
            }), 500
        
        db.session.commit()
        
        return jsonify({
            'message': 'Document updated successfully',
            'document_id': document.id,
            'update_result': update_result
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'error': str(e)
        }), 500


@api_bp.route('/documents/<int:document_id>', methods=['DELETE'])
def delete_document(document_id):
    """
    删除文档接口
    
    同时从索引中清理相关数据
    """
    try:
        document = SearchDocument.query.get(document_id)
        
        if not document:
            return jsonify({
                'error': 'Document not found'
            }), 404
        
        # 从索引中删除
        remove_result = default_indexer.remove_from_index(document_id)
        
        if remove_result['status'] != 'success':
            db.session.rollback()
            return jsonify({
                'error': f'Failed to remove from index: {remove_result.get("error", "Unknown error")}'
            }), 500
        
        # 删除文档
        db.session.delete(document)
        db.session.commit()
        
        trigger_details = {
            'document_id': document_id,
            'terms_removed': remove_result.get('terms_removed', 0)
        }
        try:
            default_snapshot_service.capture_snapshot(
                trigger_operation=TriggerOperation.DELETE,
                trigger_details=trigger_details,
                commit=True
            )
        except Exception:
            pass
        
        return jsonify({
            'message': 'Document deleted successfully',
            'document_id': document_id,
            'remove_result': remove_result
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'error': str(e)
        }), 500


@api_bp.route('/search', methods=['GET'])
def search():
    """
    关键词搜索接口
    
    查询参数：
    - q: 搜索关键词（必填）
    - doc_type: 按文档类型过滤（可选）
    - tags: 按标签过滤，多个标签用逗号分隔（可选）
    - limit: 返回结果数量限制，默认100（可选）
    - offset: 分页偏移量，默认0（可选）
    """
    query = request.args.get('q', '')
    doc_type = request.args.get('doc_type')
    tags_param = request.args.get('tags')
    limit = request.args.get('limit', 100, type=int)
    offset = request.args.get('offset', 0, type=int)
    
    if not query:
        return jsonify({
            'error': 'Search query is required'
        }), 400
    
    try:
        # 解析标签
        tags = [tag.strip() for tag in tags_param.split(',')] if tags_param else None
        
        # 执行搜索
        search_result = default_searcher.search(
            query=query,
            doc_type=doc_type,
            tags=tags,
            limit=limit,
            offset=offset
        )
        
        return jsonify(search_result)
        
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 500


@api_bp.route('/index/rebuild', methods=['POST'])
def rebuild_index():
    """
    重建索引接口
    
    清空现有索引并重新索引所有文档
    """
    try:
        # 检查是否有正在运行的重建任务
        running_jobs = IndexJob.query.filter_by(
            job_type='rebuild',
            status='running'
        ).count()
        
        if running_jobs > 0:
            return jsonify({
                'error': 'An index rebuild job is already running'
            }), 400
        
        # 执行重建
        rebuild_result = default_indexer.rebuild_index()
        
        return jsonify(rebuild_result)
        
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 500


@api_bp.route('/stats', methods=['GET'])
def get_stats():
    """
    获取索引统计信息
    
    返回当前索引和搜索统计信息，同时包含最近的快照和最近一次重建索引的结果。
    
    响应字段说明：
    - 核心指标：total_documents, total_terms, total_index_entries
    - 任务状态：pending_jobs, running_jobs, recent_jobs
    - 搜索配置：field_weights
    - 最新快照：latest_snapshot（包含完整的快照信息）
    - 最近重建：last_rebuild（最近一次 rebuild 的结果摘要）
    """
    try:
        index_stats = default_indexer.get_index_stats()
        search_stats = default_searcher.search_stats()
        
        stats = {
            **index_stats,
            **search_stats,
            'recent_jobs': [],
            'latest_snapshot': None,
            'last_rebuild': None
        }
        
        recent_jobs = IndexJob.query.order_by(
            IndexJob.created_at.desc()
        ).limit(10).all()
        
        stats['recent_jobs'] = [job.to_dict() for job in recent_jobs]
        
        latest_snapshot = IndexStatsSnapshot.query.order_by(
            IndexStatsSnapshot.created_at.desc()
        ).first()
        
        if latest_snapshot:
            stats['latest_snapshot'] = latest_snapshot.to_dict()
        
        last_rebuild_job = IndexJob.query.filter_by(
            job_type='rebuild'
        ).order_by(IndexJob.created_at.desc()).first()
        
        if last_rebuild_job:
            stats['last_rebuild'] = {
                'job_id': last_rebuild_job.id,
                'status': last_rebuild_job.status,
                'started_at': last_rebuild_job.started_at.isoformat() if last_rebuild_job.started_at else None,
                'completed_at': last_rebuild_job.completed_at.isoformat() if last_rebuild_job.completed_at else None,
                'message': last_rebuild_job.message,
                'document_id': last_rebuild_job.document_id
            }
        
        return jsonify(stats)
        
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 500


@api_bp.route('/stats/snapshots', methods=['GET'])
def get_stats_snapshots():
    """
    获取统计历史快照列表（只读接口）
    
    查询参数：
    - limit: 返回结果数量限制，默认10，最大100（可选）
    - page: 页码，默认1（可选）
    - operation: 按操作类型筛选（可选），可选值：batch_import, batch_create, delete, archive, rebuild, manual
    
    响应示例：
    {
        "total": 50,
        "page": 1,
        "per_page": 10,
        "pages": 5,
        "has_next": true,
        "has_prev": false,
        "snapshots": [
            {
                "id": 1,
                "total_documents": 100,
                "total_terms": 500,
                "total_index_entries": 1200,
                "last_rebuild": {
                    "status": "completed",
                    "documents_indexed": 100,
                    "total_terms": 500,
                    "started_at": "2024-01-01T10:00:00",
                    "completed_at": "2024-01-01T10:05:00",
                    "error_message": null
                },
                "trigger": {
                    "operation": "rebuild",
                    "details": {
                        "status": "success",
                        "documents_indexed": 100,
                        "total_terms": 500
                    }
                },
                "created_at": "2024-01-01T10:05:00",
                "updated_at": "2024-01-01T10:05:00"
            }
        ]
    }
    """
    try:
        limit = request.args.get('limit', 10, type=int)
        page = request.args.get('page', 1, type=int)
        operation = request.args.get('operation')
        
        if limit > 100:
            limit = 100
        if limit < 1:
            limit = 10
        if page < 1:
            page = 1
        
        if operation:
            valid_operations = [
                'batch_import', 'batch_create', 'delete', 
                'archive', 'rebuild', 'manual'
            ]
            if operation not in valid_operations:
                return jsonify({
                    'error': f'Invalid operation. Valid values: {", ".join(valid_operations)}'
                }), 400
            
            snapshots = IndexStatsSnapshot.query.filter_by(
                trigger_operation=operation
            ).order_by(
                IndexStatsSnapshot.created_at.desc()
            ).paginate(page=page, per_page=limit, error_out=False)
        else:
            snapshots = IndexStatsSnapshot.query.order_by(
                IndexStatsSnapshot.created_at.desc()
            ).paginate(page=page, per_page=limit, error_out=False)
        
        return jsonify({
            'total': snapshots.total,
            'page': snapshots.page,
            'per_page': snapshots.per_page,
            'pages': snapshots.pages,
            'has_next': snapshots.has_next,
            'has_prev': snapshots.has_prev,
            'snapshots': [s.to_dict() for s in snapshots.items]
        })
        
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 500


@api_bp.route('/stats/snapshots/<int:snapshot_id>', methods=['GET'])
def get_stats_snapshot_by_id(snapshot_id):
    """
    获取单个统计快照详情（只读接口）
    
    路径参数：
    - snapshot_id: 快照ID
    
    响应示例：
    {
        "id": 1,
        "total_documents": 100,
        "total_terms": 500,
        "total_index_entries": 1200,
        "last_rebuild": {
            "status": "completed",
            "documents_indexed": 100,
            "total_terms": 500,
            "started_at": "2024-01-01T10:00:00",
            "completed_at": "2024-01-01T10:05:00",
            "error_message": null
        },
        "trigger": {
            "operation": "rebuild",
            "details": {
                "status": "success",
                "documents_indexed": 100,
                "total_terms": 500
            }
        },
        "created_at": "2024-01-01T10:05:00",
        "updated_at": "2024-01-01T10:05:00"
    }
    """
    try:
        snapshot = IndexStatsSnapshot.query.get(snapshot_id)
        
        if not snapshot:
            return jsonify({
                'error': 'Snapshot not found'
            }), 404
        
        return jsonify(snapshot.to_dict())
        
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 500


@api_bp.route('/documents', methods=['GET'])
def list_documents():
    """
    列出所有文档（用于管理和调试）
    
    查询参数：
    - limit: 返回结果数量限制，默认100（可选）
    - offset: 分页偏移量，默认0（可选）
    """
    limit = request.args.get('limit', 100, type=int)
    offset = request.args.get('offset', 0, type=int)
    
    try:
        # 按创建时间倒序排列
        documents = SearchDocument.query.order_by(
            SearchDocument.created_at.desc()
        ).offset(offset).limit(limit).all()
        
        total = SearchDocument.query.count()
        
        return jsonify({
            'total': total,
            'limit': limit,
            'offset': offset,
            'documents': [doc.to_dict() for doc in documents]
        })
        
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 500


@api_bp.route('/documents/batch', methods=['POST'])
def create_documents_batch():
    """
    批量创建文档接口
    
    允许一次提交多篇文档并逐条建立索引，支持部分失败。
    
    请求体格式：
    {
        "documents": [
            {
                "title": "文档标题1",
                "content": "文档正文1",
                "doc_type": "文档类型（可选）",
                "tags": ["标签1", "标签2"]（可选）
            },
            {
                "title": "文档标题2",
                "content": "文档正文2",
                "doc_type": "文档类型（可选）",
                "tags": ["标签3", "标签4"]（可选）
            }
        ]
    }
    """
    data = request.get_json()
    
    if not data or 'documents' not in data:
        return jsonify({
            'error': 'Missing "documents" field in request body'
        }), 400
    
    documents = data['documents']
    
    if not isinstance(documents, list):
        return jsonify({
            'error': '"documents" must be an array'
        }), 400
    
    if len(documents) == 0:
        return jsonify({
            'error': 'Documents array cannot be empty'
        }), 400
    
    validation_errors = []
    valid_doc_data = []
    
    for idx, doc in enumerate(documents):
        if not isinstance(doc, dict):
            validation_errors.append({
                'index': idx,
                'error': 'Each document must be an object'
            })
            continue
        
        if 'title' not in doc or not doc.get('title'):
            validation_errors.append({
                'index': idx,
                'error': 'Title is required and cannot be empty'
            })
            continue
        
        if 'content' not in doc or not doc.get('content'):
            validation_errors.append({
                'index': idx,
                'error': 'Content is required and cannot be empty'
            })
            continue
        
        if 'tags' in doc and doc['tags'] is not None:
            if not isinstance(doc['tags'], list):
                validation_errors.append({
                    'index': idx,
                    'error': 'Tags must be an array of strings'
                })
                continue
        
        valid_doc_data.append((idx, doc))
    
    if validation_errors:
        return jsonify({
            'status': 'validation_failed',
            'total': len(documents),
            'success_count': 0,
            'failed_count': len(validation_errors),
            'validation_errors': validation_errors,
            'error': 'Some documents failed validation'
        }), 400
    
    original_index_map = {new_idx: original_idx for new_idx, (original_idx, _) in enumerate(valid_doc_data)}
    valid_docs_only = [doc_data for _, doc_data in valid_doc_data]
    
    batch_result = default_indexer.index_documents_batch(valid_docs_only)
    
    for result in batch_result['results']:
        original_idx = original_index_map.get(result['index'], result['index'])
        result['index'] = original_idx
    
    batch_result['results'].sort(key=lambda x: x['index'])
    
    if batch_result['status'] == 'success':
        http_status = 201
    elif batch_result['status'] == 'partial':
        http_status = 207
    else:
        http_status = 500
    
    return jsonify({
        'status': batch_result['status'],
        'total': batch_result['total'],
        'success_count': batch_result['success_count'],
        'failed_count': batch_result['failed_count'],
        'results': batch_result['results']
    }), http_status


@api_bp.route('/documents/export', methods=['GET'])
def export_documents():
    """
    导出文档接口
    
    将 SearchDocument 批量导出为 JSON 格式。
    
    查询参数：
    - document_ids: 要导出的文档ID列表，用逗号分隔（可选，不提供则导出所有）
    - include_metadata: 是否包含元数据（created_at, updated_at），默认 true（可选）
    
    响应示例：
    {
        "total": 10,
        "documents": [
            {
                "title": "文档标题",
                "content": "文档内容",
                "doc_type": "类型",
                "tags": ["标签1", "标签2"],
                "created_at": "2024-01-01T00:00:00",
                "updated_at": "2024-01-01T00:00:00"
            }
        ]
    }
    """
    try:
        document_ids_param = request.args.get('document_ids')
        include_metadata_param = request.args.get('include_metadata', 'true')
        
        document_ids = None
        if document_ids_param:
            try:
                document_ids = [int(id.strip()) for id in document_ids_param.split(',')]
            except ValueError:
                return jsonify({
                    'error': 'Invalid document_ids format. Must be comma-separated integers.'
                }), 400
        
        include_metadata = include_metadata_param.lower() == 'true'
        
        export_result = default_indexer.export_documents(
            document_ids=document_ids,
            include_metadata=include_metadata
        )
        
        if 'error' in export_result:
            return jsonify({
                'error': export_result['error']
            }), 500
        
        return jsonify({
            'total': export_result['total'],
            'documents': export_result['documents']
        })
        
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 500


@api_bp.route('/documents/import', methods=['POST'])
def import_documents():
    """
    导入文档接口
    
    从 JSON 批量导入文档并自动建索引。
    支持部分失败：单个文档创建或索引失败不会影响其他文档。
    
    请求体格式：
    {
        "documents": [
            {
                "id": 1,  // 可选，用于覆盖已有文档
                "title": "文档标题",
                "content": "文档内容",
                "doc_type": "类型（可选）",
                "tags": ["标签1", "标签2"]（可选）,
                "created_at": "2024-01-01T00:00:00"（可选）,
                "updated_at": "2024-01-01T00:00:00"（可选）
            }
        ],
        "allow_overwrite": false,  // 是否允许覆盖已有文档（通过ID判断），默认 false
        "rebuild_index_after": false  // 是否在导入后立即重建索引，默认 false
    }
    
    响应示例（全部成功）：
    {
        "status": "success",
        "total": 2,
        "success_count": 2,
        "failed_count": 0,
        "created_count": 2,
        "updated_count": 0,
        "results": [
            {
                "index": 0,
                "status": "success",
                "document_id": 1,
                "index_result": { ... },
                "operation": "create"
            },
            {
                "index": 1,
                "status": "success",
                "document_id": 2,
                "index_result": { ... },
                "operation": "create"
            }
        ]
    }
    
    响应示例（部分成功）：
    {
        "status": "partial",
        "total": 3,
        "success_count": 2,
        "failed_count": 1,
        "created_count": 1,
        "updated_count": 1,
        "results": [
            {
                "index": 0,
                "status": "success",
                "document_id": 1,
                "operation": "update"
            },
            {
                "index": 1,
                "status": "failed",
                "error": "Title is required and cannot be empty"
            },
            {
                "index": 2,
                "status": "success",
                "document_id": 3,
                "operation": "create"
            }
        ]
    }
    
    HTTP 状态码说明：
    - 201 Created: 所有文档都成功导入
    - 207 Multi-Status: 部分成功，部分失败
    - 400 Bad Request: 验证错误或请求格式错误
    - 500 Internal Server Error: 全部失败或服务器错误
    """
    data = request.get_json()
    
    if not data or 'documents' not in data:
        return jsonify({
            'error': 'Missing "documents" field in request body'
        }), 400
    
    documents = data['documents']
    
    if not isinstance(documents, list):
        return jsonify({
            'error': '"documents" must be an array'
        }), 400
    
    if len(documents) == 0:
        return jsonify({
            'error': 'Documents array cannot be empty'
        }), 400
    
    max_count = current_app.config.get('IMPORT_MAX_COUNT', 1000)
    if len(documents) > max_count:
        return jsonify({
            'error': f'Maximum import count exceeded. Maximum: {max_count}, provided: {len(documents)}'
        }), 400
    
    allow_overwrite = data.get('allow_overwrite', current_app.config.get('IMPORT_ALLOW_OVERWRITE', False))
    rebuild_index_after = data.get('rebuild_index_after', False)
    
    validation_results = []
    valid_doc_data = []
    failed_count_from_validation = 0
    
    for idx, doc in enumerate(documents):
        errors = SearchDocument.validate_dict(doc, idx)
        if errors:
            for error in errors:
                validation_results.append({
                    'index': idx,
                    'status': 'failed',
                    'document_id': None,
                    'error': error['error']
                })
            failed_count_from_validation += 1
        else:
            valid_doc_data.append((idx, doc))
    
    all_results = []
    success_count = 0
    failed_count = failed_count_from_validation
    created_count = 0
    updated_count = 0
    rebuild_index_result = None
    
    if valid_doc_data:
        original_index_map = {new_idx: original_idx for new_idx, (original_idx, _) in enumerate(valid_doc_data)}
        valid_docs_only = [doc_data for _, doc_data in valid_doc_data]
        
        import_result = default_indexer.import_documents(
            valid_docs_only,
            allow_overwrite=allow_overwrite,
            rebuild_index_after=rebuild_index_after
        )
        
        for result in import_result['results']:
            original_idx = original_index_map.get(result['index'], result['index'])
            result['index'] = original_idx
            
            if result['status'] == 'success':
                success_count += 1
                if result.get('operation') == 'create':
                    created_count += 1
                elif result.get('operation') == 'update':
                    updated_count += 1
            else:
                failed_count += 1
        
        all_results = import_result['results']
        
        if 'rebuild_index' in import_result:
            rebuild_index_result = import_result['rebuild_index']
    
    all_results.extend(validation_results)
    all_results.sort(key=lambda x: x['index'])
    
    total = len(documents)
    
    if failed_count == 0:
        overall_status = 'success'
        http_status = 201
    elif success_count == 0:
        overall_status = 'failed'
        http_status = 500
    else:
        overall_status = 'partial'
        http_status = 207
    
    response_data = {
        'status': overall_status,
        'total': total,
        'success_count': success_count,
        'failed_count': failed_count,
        'created_count': created_count,
        'updated_count': updated_count,
        'results': all_results
    }
    
    if rebuild_index_result:
        response_data['rebuild_index'] = rebuild_index_result
    
    return jsonify(response_data), http_status
