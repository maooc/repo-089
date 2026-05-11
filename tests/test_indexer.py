import pytest
from app import db
from app.models import SearchDocument, SearchTerm, InvertedIndex, IndexJob
from app.services.indexer import SimpleIndexer, default_indexer
from app.services.tokenizer import SimpleTokenizer


class TestSimpleIndexer:
    """测试索引器"""
    
    def test_index_document(self, app):
        """测试索引单个文档"""
        with app.app_context():
            # 创建文档
            doc = SearchDocument(
                title='Python 编程入门',
                content='Python 是一种简单易学的编程语言。',
                doc_type='tutorial',
                tags='python,programming'
            )
            db.session.add(doc)
            db.session.commit()
            
            # 索引文档
            result = default_indexer.index_document(doc)
            
            # 检查索引结果
            assert result['status'] == 'success'
            assert result['document_id'] == doc.id
            assert result['terms_added'] > 0
            
            # 检查词项是否被创建
            terms = SearchTerm.query.all()
            assert len(terms) > 0
            
            # 检查倒排索引是否被创建
            index_entries = InvertedIndex.query.all()
            assert len(index_entries) > 0
    
    def test_update_index(self, app):
        """测试更新文档索引"""
        with app.app_context():
            # 创建并索引第一个版本的文档
            doc = SearchDocument(
                title='Python 编程入门',
                content='Python 是一种简单易学的编程语言。',
                doc_type='tutorial',
                tags='python,programming'
            )
            db.session.add(doc)
            db.session.commit()
            
            default_indexer.index_document(doc)
            
            # 记录初始索引状态
            initial_terms_count = SearchTerm.query.count()
            initial_index_count = InvertedIndex.query.count()
            
            # 更新文档内容
            doc.title = 'Python 编程进阶'
            doc.content = 'Python 是一种功能强大的编程语言，适用于各种应用场景。'
            
            # 更新索引
            result = default_indexer.update_index(doc)
            
            # 检查更新结果
            assert result['status'] == 'success'
            assert result['document_id'] == doc.id
            
            # 检查索引是否被更新
            # 词项数量可能变化，取决于新内容
            new_terms_count = SearchTerm.query.count()
            new_index_count = InvertedIndex.query.count()
            
            # 至少应该有相同数量或更多的索引条目
            assert new_index_count > 0
    
    def test_remove_from_index(self, app):
        """测试从索引中删除文档"""
        with app.app_context():
            # 创建并索引文档
            doc = SearchDocument(
                title='Python 编程入门',
                content='Python 是一种简单易学的编程语言。',
                doc_type='tutorial',
                tags='python,programming'
            )
            db.session.add(doc)
            db.session.commit()
            
            default_indexer.index_document(doc)
            
            # 记录索引状态
            initial_terms_count = SearchTerm.query.count()
            initial_index_count = InvertedIndex.query.count()
            
            assert initial_terms_count > 0
            assert initial_index_count > 0
            
            # 从索引中删除
            result = default_indexer.remove_from_index(doc.id)
            
            # 检查删除结果
            assert result['status'] == 'success'
            assert result['document_id'] == doc.id
            assert result['terms_removed'] > 0
            
            # 检查索引是否被清理
            # 词项应该被删除（如果没有其他文档使用）
            remaining_terms = SearchTerm.query.count()
            remaining_index = InvertedIndex.query.count()
            
            # 应该没有剩余的索引条目
            assert remaining_index == 0
            # 词项也应该被删除
            assert remaining_terms == 0
    
    def test_rebuild_index(self, app, test_documents):
        """测试重建索引"""
        with app.app_context():
            # 先索引一些文档
            for doc_id in test_documents:
                doc = SearchDocument.query.get(doc_id)
                default_indexer.index_document(doc)
            
            # 记录重建前的状态
            before_terms = SearchTerm.query.count()
            before_index = InvertedIndex.query.count()
            
            # 执行重建
            result = default_indexer.rebuild_index()
            
            # 检查重建结果
            assert result['status'] == 'success'
            assert result['documents_indexed'] == len(test_documents)
            assert result['total_terms'] > 0
            
            # 检查索引任务是否被创建
            job = IndexJob.query.filter_by(job_type='rebuild').first()
            assert job is not None
            assert job.status == 'completed'
            
            # 检查索引是否被重建
            after_terms = SearchTerm.query.count()
            after_index = InvertedIndex.query.count()
            
            assert after_terms == before_terms
            assert after_index == before_index
    
    def test_index_stats(self, app, test_documents):
        """测试获取索引统计信息"""
        with app.app_context():
            # 先索引一些文档
            for doc_id in test_documents:
                doc = SearchDocument.query.get(doc_id)
                default_indexer.index_document(doc)
            
            # 获取统计信息
            stats = default_indexer.get_index_stats()
            
            # 检查统计信息
            assert stats['total_documents'] == len(test_documents)
            assert stats['total_terms'] > 0
            assert stats['total_index_entries'] > 0
            assert stats['pending_jobs'] == 0
            assert stats['running_jobs'] == 0
    
    def test_field_type_indexing(self, app):
        """测试不同字段类型的索引"""
        with app.app_context():
            # 创建文档
            doc = SearchDocument(
                title='Python 编程',
                content='Python 是一种编程语言。编程很有趣。',
                doc_type='tutorial',
                tags='python,programming'
            )
            db.session.add(doc)
            db.session.commit()
            
            # 索引文档
            default_indexer.index_document(doc)
            
            # 检查不同字段的索引
            # 'python' 应该在标题和正文中都出现
            # '编程' 也应该在标题和正文中都出现
            
            # 查找词项 'python'
            python_term = SearchTerm.query.filter_by(term='python').first()
            assert python_term is not None
            
            # 检查 'python' 在哪些字段中出现
            python_entries = InvertedIndex.query.filter_by(term_id=python_term.id).all()
            python_fields = [entry.field_type for entry in python_entries]
            
            # 'python' 应该在标题中出现
            assert 'title' in python_fields
            # 'python' 应该在正文中出现
            assert 'content' in python_fields


class TestIndexerEdgeCases:
    """测试索引器边界情况"""
    
    def test_index_empty_document(self, app):
        """测试索引空文档"""
        with app.app_context():
            # 创建空内容文档（但标题不能为空）
            doc = SearchDocument(
                title='Empty Document',
                content='',
                doc_type='test',
                tags=''
            )
            db.session.add(doc)
            db.session.commit()
            
            # 索引文档
            result = default_indexer.index_document(doc)
            
            # 应该成功索引，但没有词项
            assert result['status'] == 'success'
            assert result['content_tokens'] == 0
            
            # 标题应该被索引
            assert result['title_tokens'] > 0
    
    def test_index_same_term_multiple_times(self, app):
        """测试索引多次出现的词项"""
        with app.app_context():
            # 创建包含重复词项的文档
            doc = SearchDocument(
                title='Python Python Python',
                content='Python is great. Python is powerful. Python is easy.',
                doc_type='test',
                tags='python,python,python'
            )
            db.session.add(doc)
            db.session.commit()
            
            # 索引文档
            result = default_indexer.index_document(doc)
            
            # 检查索引结果
            assert result['status'] == 'success'
            
            # 查找 'python' 词项
            python_term = SearchTerm.query.filter_by(term='python').first()
            assert python_term is not None
            
            # 检查词项统计
            assert python_term.document_count == 1  # 只在一个文档中出现
            
            # 检查倒排索引中的出现次数
            title_entry = InvertedIndex.query.filter_by(
                term_id=python_term.id,
                field_type='title'
            ).first()
            
            content_entry = InvertedIndex.query.filter_by(
                term_id=python_term.id,
                field_type='content'
            ).first()
            
            # 标题中出现 3 次
            assert title_entry.occurrences == 3
            # 正文中出现 3 次
            assert content_entry.occurrences == 3
    
    def test_remove_nonexistent_document(self, app):
        """测试删除不存在的文档"""
        with app.app_context():
            # 尝试删除不存在的文档
            result = default_indexer.remove_from_index(999999)
            
            # 应该成功，但没有删除任何词项
            assert result['status'] == 'success'
            assert result['terms_removed'] == 0


class TestDocumentCount:
    """测试 SearchTerm.document_count 计数逻辑"""
    
    def test_single_document_multi_field(self, app):
        """测试同一词项在同一文档的多个字段中出现时，document_count 只增加一次"""
        with app.app_context():
            # 创建文档，标题和正文都包含 'python'
            doc = SearchDocument(
                title='Python 编程入门',
                content='Python 是一种简单易学的编程语言。Python 很流行。',
                doc_type='tutorial',
                tags='python,programming'
            )
            db.session.add(doc)
            db.session.commit()
            
            # 索引文档
            default_indexer.index_document(doc)
            
            # 查找词项 'python'
            python_term = SearchTerm.query.filter_by(term='python').first()
            assert python_term is not None
            
            # 检查倒排索引条目数量
            # 'python' 应该在 title 和 content 两个字段中各有一个条目
            index_entries = InvertedIndex.query.filter_by(term_id=python_term.id).all()
            assert len(index_entries) == 2  # 两个字段：title 和 content
            
            # 关键断言：document_count 应该是 1，而不是 2
            # 因为这是同一篇文档，只是在两个字段中出现
            assert python_term.document_count == 1
            
            # 检查 total_occurrences：标题 1 次 + 正文 2 次 = 3 次
            assert python_term.total_occurrences == 3
    
    def test_multiple_documents_same_term(self, app):
        """测试同一词项在多篇文档中出现时，document_count 正确增加"""
        with app.app_context():
            # 创建两篇文档，都包含 'python'
            doc1 = SearchDocument(
                title='Python 编程入门',
                content='Python 是一种简单易学的编程语言。',
                doc_type='tutorial',
                tags='python'
            )
            
            doc2 = SearchDocument(
                title='Python 数据科学',
                content='数据科学使用 Python 进行分析。',
                doc_type='guide',
                tags='python'
            )
            
            db.session.add_all([doc1, doc2])
            db.session.commit()
            
            # 索引文档
            default_indexer.index_document(doc1)
            default_indexer.index_document(doc2)
            
            # 查找词项 'python'
            python_term = SearchTerm.query.filter_by(term='python').first()
            assert python_term is not None
            
            # 检查倒排索引条目数量
            # 每篇文档在 title 和 content 两个字段中各有一个条目
            # 所以总共 4 个条目
            index_entries = InvertedIndex.query.filter_by(term_id=python_term.id).all()
            assert len(index_entries) == 4  # 2 篇文档 × 2 个字段
            
            # 关键断言：document_count 应该是 2（两篇文档）
            assert python_term.document_count == 2
    
    def test_document_count_on_update(self, app):
        """测试更新文档时，document_count 正确维护"""
        with app.app_context():
            # 创建文档，标题和正文都包含 'python'
            doc = SearchDocument(
                title='Python 编程入门',
                content='Python 是一种简单易学的编程语言。',
                doc_type='tutorial',
                tags='python'
            )
            db.session.add(doc)
            db.session.commit()
            
            # 索引文档
            default_indexer.index_document(doc)
            
            # 检查初始状态
            python_term = SearchTerm.query.filter_by(term='python').first()
            assert python_term is not None
            assert python_term.document_count == 1
            
            # 更新文档，添加新的词项
            doc.title = 'Python 编程进阶'
            doc.content = 'Python 是一种功能强大的编程语言。JavaScript 也很流行。'
            
            # 更新索引
            default_indexer.update_index(doc)
            
            # 检查 python 词项的 document_count 仍然是 1
            python_term = SearchTerm.query.filter_by(term='python').first()
            assert python_term.document_count == 1
            
            # 检查新增的 javascript 词项的 document_count 是 1
            js_term = SearchTerm.query.filter_by(term='javascript').first()
            assert js_term is not None
            assert js_term.document_count == 1
    
    def test_document_count_on_remove(self, app):
        """测试删除文档时，document_count 正确减少"""
        with app.app_context():
            # 创建两篇文档，都包含 'python'
            doc1 = SearchDocument(
                title='Python 编程入门',
                content='Python 是一种简单易学的编程语言。',
                doc_type='tutorial',
                tags='python'
            )
            
            doc2 = SearchDocument(
                title='Python 数据科学',
                content='数据科学使用 Python 进行分析。',
                doc_type='guide',
                tags='python'
            )
            
            db.session.add_all([doc1, doc2])
            db.session.commit()
            
            # 索引文档
            default_indexer.index_document(doc1)
            default_indexer.index_document(doc2)
            
            # 检查初始状态：两篇文档
            python_term = SearchTerm.query.filter_by(term='python').first()
            assert python_term.document_count == 2
            
            # 删除第一篇文档
            default_indexer.remove_from_index(doc1.id)
            
            # 检查 document_count 减少为 1
            python_term = SearchTerm.query.filter_by(term='python').first()
            assert python_term is not None  # 词项应该还存在
            assert python_term.document_count == 1
            
            # 删除第二篇文档
            default_indexer.remove_from_index(doc2.id)
            
            # 检查词项是否被删除（因为没有文档包含它了）
            python_term = SearchTerm.query.filter_by(term='python').first()
            assert python_term is None  # 词项应该被删除
