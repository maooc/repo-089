import json
from datetime import datetime
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session
from flask import current_app

from app import db
from app.models import SearchDocument, SearchTerm, InvertedIndex, IndexJob
from app.services.tokenizer import Tokenizer, default_tokenizer
from app.services.snapshot_service import default_snapshot_service, TriggerOperation


class Indexer(ABC):
    """
    索引器基类，定义通用接口
    
    为未来扩展预留空间：
    - 批量索引优化
    - 异步索引队列
    - 索引分片
    - 索引压缩
    - 权限索引
    """
    
    def __init__(self, tokenizer: Tokenizer = None):
        """
        初始化索引器
        
        Args:
            tokenizer: 分词器实例
        """
        self.tokenizer = tokenizer if tokenizer else default_tokenizer
    
    @abstractmethod
    def index_document(self, document: SearchDocument) -> Dict[str, Any]:
        """
        索引单个文档
        
        Args:
            document: 要索引的文档
            
        Returns:
            包含索引结果的字典
        """
        pass
    
    @abstractmethod
    def update_index(self, document: SearchDocument) -> Dict[str, Any]:
        """
        更新文档索引
        
        Args:
            document: 要更新的文档
            
        Returns:
            包含更新结果的字典
        """
        pass
    
    @abstractmethod
    def remove_from_index(self, document_id: int) -> Dict[str, Any]:
        """
        从索引中删除文档
        
        Args:
            document_id: 要删除的文档ID
            
        Returns:
            包含删除结果的字典
        """
        pass
    
    @abstractmethod
    def rebuild_index(self) -> Dict[str, Any]:
        """
        重建整个索引
        
        Returns:
            包含重建结果的字典
        """
        pass
    
    @abstractmethod
    def index_documents_batch(self, documents_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        批量创建并索引多个文档
        
        支持部分失败：单个文档创建或索引失败不会影响其他文档。
        每个文档使用独立的事务处理。
        
        Args:
            documents_data: 文档数据列表，每个元素是包含 title, content, doc_type, tags 的字典
            
        Returns:
            包含批处理结果的字典，包括：
            - total: 总文档数
            - success_count: 成功数量
            - failed_count: 失败数量
            - status: 整体状态 (success/partial/failed)
            - results: 每条记录的详细结果，包括 document_id 或错误信息
        """
        pass
    
    @abstractmethod
    def import_documents(self, documents_data: List[Dict[str, Any]], 
                         allow_overwrite: bool = False,
                         rebuild_index_after: bool = False) -> Dict[str, Any]:
        """
        批量导入文档
        
        支持部分失败：单个文档创建或索引失败不会影响其他文档。
        每个文档使用独立的事务处理。
        
        Args:
            documents_data: 文档数据列表，每个元素是包含 title, content, doc_type, tags 的字典
            allow_overwrite: 是否允许覆盖已有文档（通过ID判断）
            rebuild_index_after: 是否在导入后立即重建索引
            
        Returns:
            包含导入结果的字典，包括：
            - total: 总文档数
            - success_count: 成功数量
            - failed_count: 失败数量
            - created_count: 新建数量
            - updated_count: 更新数量
            - status: 整体状态 (success/partial/failed)
            - results: 每条记录的详细结果，包括 document_id 或错误信息
        """
        pass
    
    @abstractmethod
    def export_documents(self, document_ids: Optional[List[int]] = None,
                         include_metadata: bool = True) -> Dict[str, Any]:
        """
        批量导出文档
        
        Args:
            document_ids: 要导出的文档ID列表，如果为 None 则导出所有文档
            include_metadata: 是否包含元数据（created_at, updated_at）
            
        Returns:
            包含导出结果的字典，包括：
            - total: 总文档数
            - documents: 文档数据列表
        """
        pass


class SimpleIndexer(Indexer):
    """
    简单索引器实现
    
    实现核心的倒排索引构建、更新和删除功能
    """
    
    def __init__(self, tokenizer: Tokenizer = None, session: Session = None):
        """
        初始化简单索引器
        
        Args:
            tokenizer: 分词器实例
            session: 数据库会话（可选，用于测试）
        """
        super().__init__(tokenizer)
        self.session = session if session else db.session
    
    def index_document(self, document: SearchDocument) -> Dict[str, Any]:
        """
        索引单个文档
        
        流程：
        1. 对标题和正文分别分词
        2. 计算词项频率
        3. 创建或更新 SearchTerm 记录
        4. 创建 InvertedIndex 记录
        5. 更新词项统计信息
        
        Args:
            document: 要索引的文档
            
        Returns:
            包含索引结果的字典
        """
        result = {
            'document_id': document.id,
            'title_tokens': 0,
            'content_tokens': 0,
            'terms_added': 0,
            'status': 'success'
        }
        
        try:
            # 处理标题
            title_tokens = self.tokenizer.tokenize(document.title)
            result['title_tokens'] = len(title_tokens)
            
            # 处理正文
            content_tokens = self.tokenizer.tokenize(document.content)
            result['content_tokens'] = len(content_tokens)
            
            # 按字段类型和词项统计词频
            title_term_freq = self._calculate_term_frequencies(title_tokens)
            content_term_freq = self._calculate_term_frequencies(content_tokens)
            
            # 处理标题字段的索引
            for term, positions in title_term_freq.items():
                self._add_to_index(term, document.id, 'title', len(positions), positions)
                result['terms_added'] += 1
            
            # 处理正文字段的索引
            for term, positions in content_term_freq.items():
                self._add_to_index(term, document.id, 'content', len(positions), positions)
                result['terms_added'] += 1
            
            # 提交事务
            self.session.commit()
            
        except Exception as e:
            self.session.rollback()
            result['status'] = 'failed'
            result['error'] = str(e)
        
        return result
    
    def update_index(self, document: SearchDocument) -> Dict[str, Any]:
        """
        更新文档索引
        
        流程：
        1. 删除旧的索引条目
        2. 重新索引文档
        
        Args:
            document: 要更新的文档
            
        Returns:
            包含更新结果的字典
        """
        # 先删除旧索引
        remove_result = self.remove_from_index(document.id)
        
        if remove_result['status'] != 'success':
            return {
                'document_id': document.id,
                'status': 'failed',
                'error': f'Failed to remove old index: {remove_result.get("error", "Unknown error")}'
            }
        
        # 重新索引
        return self.index_document(document)
    
    def remove_from_index(self, document_id: int) -> Dict[str, Any]:
        """
        从索引中删除文档
        
        流程：
        1. 查找所有相关的倒排索引条目
        2. 更新相关词项的统计信息
        3. 删除倒排索引条目
        4. 如果词项不再有任何文档，删除词项
        
        Args:
            document_id: 要删除的文档ID
            
        Returns:
            包含删除结果的字典
        """
        result = {
            'document_id': document_id,
            'terms_removed': 0,
            'status': 'success'
        }
        
        try:
            # 查找所有相关的倒排索引条目
            index_entries = InvertedIndex.query.filter_by(document_id=document_id).all()
            
            # 按词项分组统计
            term_stats = {}
            for entry in index_entries:
                if entry.term_id not in term_stats:
                    term_stats[entry.term_id] = {
                        'document_count': 1,  # 每个词项在每个文档中只算一次
                        'total_occurrences': 0
                    }
                term_stats[entry.term_id]['total_occurrences'] += entry.occurrences
            
            # 更新词项统计信息
            for term_id, stats in term_stats.items():
                term = SearchTerm.query.get(term_id)
                if term:
                    term.document_count -= stats['document_count']
                    term.total_occurrences -= stats['total_occurrences']
                    
                    # 如果词项不再有任何文档，删除词项
                    if term.document_count <= 0:
                        self.session.delete(term)
            
            # 删除倒排索引条目
            for entry in index_entries:
                self.session.delete(entry)
                result['terms_removed'] += 1
            
            # 提交事务
            self.session.commit()
            
        except Exception as e:
            self.session.rollback()
            result['status'] = 'failed'
            result['error'] = str(e)
        
        return result
    
    def rebuild_index(self) -> Dict[str, Any]:
        """
        重建整个索引
        
        流程：
        1. 创建索引重建任务
        2. 清空现有索引
        3. 遍历所有文档并重新索引
        4. 更新任务状态
        
        Returns:
            包含重建结果的字典
        """
        result = {
            'status': 'success',
            'documents_indexed': 0,
            'total_terms': 0,
            'start_time': datetime.utcnow().isoformat(),
            'end_time': None
        }
        
        # 创建索引重建任务
        job = IndexJob(
            job_type='rebuild',
            status='running',
            started_at=datetime.utcnow()
        )
        self.session.add(job)
        self.session.commit()
        
        try:
            # 清空现有索引
            InvertedIndex.query.delete()
            SearchTerm.query.delete()
            self.session.commit()
            
            # 获取所有文档
            documents = SearchDocument.query.all()
            
            # 重新索引每个文档
            for doc in documents:
                index_result = self.index_document(doc)
                if index_result['status'] == 'success':
                    result['documents_indexed'] += 1
            
            # 统计总词项数
            result['total_terms'] = SearchTerm.query.count()
            
            # 更新任务状态
            job.status = 'completed'
            job.completed_at = datetime.utcnow()
            job.message = f'Successfully rebuilt index: {result["documents_indexed"]} documents, {result["total_terms"]} terms'
            
        except Exception as e:
            self.session.rollback()
            result['status'] = 'failed'
            result['error'] = str(e)
            
            # 更新任务状态
            job.status = 'failed'
            job.message = f'Failed to rebuild index: {str(e)}'
        
        # 提交任务状态更新
        self.session.commit()
        
        trigger_details = {
            'status': result['status'],
            'documents_indexed': result['documents_indexed'],
            'total_terms': result.get('total_terms', 0)
        }
        if result['status'] == 'failed' and 'error' in result:
            trigger_details['error'] = result['error']
        
        try:
            default_snapshot_service.capture_snapshot(
                trigger_operation=TriggerOperation.REBUILD,
                trigger_details=trigger_details,
                commit=True
            )
        except Exception:
            pass
        
        result['end_time'] = datetime.utcnow().isoformat()
        return result
    
    def _calculate_term_frequencies(self, tokens: List[Tuple[str, int]]) -> Dict[str, List[int]]:
        """
        计算词项频率和位置
        
        Args:
            tokens: 分词结果，格式为 [(词项, 位置), ...]
            
        Returns:
            词项到位置列表的映射
        """
        term_positions = {}
        for token, position in tokens:
            if token not in term_positions:
                term_positions[token] = []
            term_positions[token].append(position)
        return term_positions
    
    def _add_to_index(self, term: str, document_id: int, field_type: str, 
                       occurrences: int, positions: List[int]) -> None:
        """
        添加词项到倒排索引
        
        Args:
            term: 词项
            document_id: 文档ID
            field_type: 字段类型 ('title' 或 'content')
            occurrences: 出现次数
            positions: 位置列表
        """
        # 查找或创建词项
        search_term = SearchTerm.query.filter_by(term=term).first()
        
        if not search_term:
            search_term = SearchTerm(
                term=term,
                document_count=0,
                total_occurrences=0
            )
            self.session.add(search_term)
            self.session.flush()  # 获取ID
        
        # 检查是否已存在该词项、文档、字段的组合
        existing_index = InvertedIndex.query.filter_by(
            term_id=search_term.id,
            document_id=document_id,
            field_type=field_type
        ).first()
        
        if existing_index:
            # 更新现有索引条目
            # 先更新词项统计
            search_term.total_occurrences -= existing_index.occurrences
            
            # 更新索引条目
            existing_index.occurrences = occurrences
            existing_index.positions = json.dumps(positions)
        else:
            # 检查该词项是否已经在该文档的其他字段中出现过
            # 只有当这是该词项在该文档中第一次出现时，才增加 document_count
            existing_doc_entries = InvertedIndex.query.filter_by(
                term_id=search_term.id,
                document_id=document_id
            ).count()
            
            # 创建新的索引条目
            new_index = InvertedIndex(
                term_id=search_term.id,
                document_id=document_id,
                field_type=field_type,
                occurrences=occurrences,
                positions=json.dumps(positions)
            )
            self.session.add(new_index)
            
            # 如果之前没有其他条目，则这是该词项在该文档中第一次出现
            if existing_doc_entries == 0:
                search_term.document_count += 1
        
        # 更新总出现次数
        search_term.total_occurrences += occurrences
    
    def index_documents_batch(self, documents_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        批量创建并索引多个文档
        
        支持部分失败：单个文档创建或索引失败不会影响其他文档。
        每个文档使用独立的事务处理。
        
        这是真正的批量能力实现，不仅仅是循环调用单条接口。
        它统一管理批处理状态、错误收集和结果汇总。
        
        Args:
            documents_data: 文档数据列表，每个元素是包含 title, content, doc_type, tags 的字典
            
        Returns:
            包含批处理结果的字典，包括：
            - total: 总文档数
            - success_count: 成功数量
            - failed_count: 失败数量
            - status: 整体状态 (success/partial/failed)
            - results: 每条记录的详细结果，包括 document_id 或错误信息
        """
        result = {
            'total': len(documents_data),
            'success_count': 0,
            'failed_count': 0,
            'status': 'success',
            'results': []
        }
        
        for index, doc_data in enumerate(documents_data):
            doc_result = {
                'index': index,
                'status': 'success',
                'document_id': None,
                'index_result': None,
                'error': None
            }
            
            try:
                document = SearchDocument(
                    title=doc_data['title'],
                    content=doc_data['content'],
                    doc_type=doc_data.get('doc_type'),
                    tags=','.join(doc_data['tags']) if doc_data.get('tags') else None
                )
                
                self.session.add(document)
                self.session.flush()
                
                doc_result['document_id'] = document.id
                
                index_result = self.index_document(document)
                
                if index_result['status'] == 'success':
                    doc_result['index_result'] = index_result
                    result['success_count'] += 1
                else:
                    self.session.rollback()
                    doc_result['status'] = 'failed'
                    doc_result['document_id'] = None
                    doc_result['error'] = index_result.get('error', 'Indexing failed')
                    result['failed_count'] += 1
                    
            except Exception as e:
                self.session.rollback()
                doc_result['status'] = 'failed'
                doc_result['document_id'] = None
                doc_result['error'] = str(e)
                result['failed_count'] += 1
            
            result['results'].append(doc_result)
        
        if result['failed_count'] == 0:
            result['status'] = 'success'
        elif result['success_count'] == 0:
            result['status'] = 'failed'
        else:
            result['status'] = 'partial'
        
        if result['success_count'] > 0:
            trigger_details = {
                'status': result['status'],
                'total': result['total'],
                'success_count': result['success_count'],
                'failed_count': result['failed_count']
            }
            try:
                default_snapshot_service.capture_snapshot(
                    trigger_operation=TriggerOperation.BATCH_CREATE,
                    trigger_details=trigger_details,
                    commit=True
                )
            except Exception:
                pass
        
        return result
    
    def get_index_stats(self) -> Dict[str, Any]:
        """
        获取索引统计信息
        
        Returns:
            包含索引统计信息的字典
        """
        return {
            'total_documents': SearchDocument.query.count(),
            'total_terms': SearchTerm.query.count(),
            'total_index_entries': InvertedIndex.query.count(),
            'pending_jobs': IndexJob.query.filter_by(status='pending').count(),
            'running_jobs': IndexJob.query.filter_by(status='running').count()
        }
    
    def import_documents(self, documents_data: List[Dict[str, Any]], 
                         allow_overwrite: bool = False,
                         rebuild_index_after: bool = False) -> Dict[str, Any]:
        """
        批量导入文档
        
        支持部分失败：单个文档创建或索引失败不会影响其他文档。
        每个文档使用独立的事务处理。
        
        Args:
            documents_data: 文档数据列表，每个元素是包含 title, content, doc_type, tags 的字典
            allow_overwrite: 是否允许覆盖已有文档（通过ID判断）
            rebuild_index_after: 是否在导入后立即重建索引
            
        Returns:
            包含导入结果的字典，包括：
            - total: 总文档数
            - success_count: 成功数量
            - failed_count: 失败数量
            - created_count: 新建数量
            - updated_count: 更新数量
            - status: 整体状态 (success/partial/failed)
            - results: 每条记录的详细结果，包括 document_id 或错误信息
        """
        result = {
            'total': len(documents_data),
            'success_count': 0,
            'failed_count': 0,
            'created_count': 0,
            'updated_count': 0,
            'status': 'success',
            'results': []
        }
        
        imported_document_ids = []
        
        for index, doc_data in enumerate(documents_data):
            doc_result = {
                'index': index,
                'status': 'success',
                'document_id': None,
                'index_result': None,
                'error': None,
                'operation': None
            }
            
            try:
                existing_doc = None
                if allow_overwrite and 'id' in doc_data and doc_data['id']:
                    existing_doc = SearchDocument.query.get(doc_data['id'])
                
                if existing_doc:
                    existing_doc.update_from_dict(doc_data)
                    doc_result['operation'] = 'update'
                    result['updated_count'] += 1
                    
                    update_result = self.update_index(existing_doc)
                    
                    if update_result['status'] == 'success':
                        doc_result['index_result'] = update_result
                        doc_result['document_id'] = existing_doc.id
                        result['success_count'] += 1
                        imported_document_ids.append(existing_doc.id)
                    else:
                        self.session.rollback()
                        doc_result['status'] = 'failed'
                        doc_result['error'] = update_result.get('error', 'Index update failed')
                        result['failed_count'] += 1
                else:
                    document = SearchDocument.from_dict(doc_data, preserve_id=allow_overwrite)
                    
                    self.session.add(document)
                    self.session.flush()
                    
                    doc_result['document_id'] = document.id
                    doc_result['operation'] = 'create'
                    result['created_count'] += 1
                    
                    index_result = self.index_document(document)
                    
                    if index_result['status'] == 'success':
                        doc_result['index_result'] = index_result
                        result['success_count'] += 1
                        imported_document_ids.append(document.id)
                    else:
                        self.session.rollback()
                        doc_result['status'] = 'failed'
                        doc_result['document_id'] = None
                        doc_result['error'] = index_result.get('error', 'Indexing failed')
                        result['failed_count'] += 1
                        
            except Exception as e:
                self.session.rollback()
                doc_result['status'] = 'failed'
                doc_result['document_id'] = None
                doc_result['error'] = str(e)
                result['failed_count'] += 1
            
            result['results'].append(doc_result)
        
        if rebuild_index_after and result['success_count'] > 0:
            rebuild_result = self.rebuild_index()
            result['rebuild_index'] = rebuild_result
        
        if result['failed_count'] == 0:
            result['status'] = 'success'
        elif result['success_count'] == 0:
            result['status'] = 'failed'
        else:
            result['status'] = 'partial'
        
        if result['success_count'] > 0 and not rebuild_index_after:
            trigger_details = {
                'status': result['status'],
                'total': result['total'],
                'success_count': result['success_count'],
                'failed_count': result['failed_count'],
                'created_count': result['created_count'],
                'updated_count': result['updated_count'],
                'allow_overwrite': allow_overwrite
            }
            try:
                default_snapshot_service.capture_snapshot(
                    trigger_operation=TriggerOperation.BATCH_IMPORT,
                    trigger_details=trigger_details,
                    commit=True
                )
            except Exception:
                pass
        
        return result
    
    def export_documents(self, document_ids: Optional[List[int]] = None,
                         include_metadata: bool = True) -> Dict[str, Any]:
        """
        批量导出文档
        
        Args:
            document_ids: 要导出的文档ID列表，如果为 None 则导出所有文档
            include_metadata: 是否包含元数据（created_at, updated_at）
            
        Returns:
            包含导出结果的字典，包括：
            - total: 总文档数
            - documents: 文档数据列表
        """
        result = {
            'total': 0,
            'documents': []
        }
        
        try:
            if document_ids:
                documents = SearchDocument.query.filter(
                    SearchDocument.id.in_(document_ids)
                ).order_by(SearchDocument.id.asc()).all()
            else:
                documents = SearchDocument.query.order_by(SearchDocument.id.asc()).all()
            
            result['total'] = len(documents)
            result['documents'] = [
                doc.to_export_dict(include_metadata=include_metadata) 
                for doc in documents
            ]
            
        except Exception as e:
            result['error'] = str(e)
        
        return result


# 提供默认的索引器实例
default_indexer = SimpleIndexer()
