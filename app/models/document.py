from datetime import datetime
from typing import Dict, Any, List, Optional
from app import db

class SearchDocument(db.Model):
    __tablename__ = 'search_documents'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False, index=True)
    content = db.Column(db.Text, nullable=False)
    doc_type = db.Column(db.String(50), nullable=True, index=True)
    tags = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'content': self.content,
            'doc_type': self.doc_type,
            'tags': self.tags.split(',') if self.tags else [],
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }
    
    def to_export_dict(self, include_metadata: bool = True) -> Dict[str, Any]:
        """
        导出文档为字典格式，用于JSON导出
        
        Args:
            include_metadata: 是否包含元数据（created_at, updated_at）
            
        Returns:
            包含文档数据的字典
        """
        result = {
            'id': self.id,
            'title': self.title,
            'content': self.content,
            'doc_type': self.doc_type,
            'tags': self.tags.split(',') if self.tags else []
        }
        
        if include_metadata:
            result['created_at'] = self.created_at.isoformat() if self.created_at else None
            result['updated_at'] = self.updated_at.isoformat() if self.updated_at else None
        
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any], preserve_id: bool = False) -> 'SearchDocument':
        """
        从字典创建文档实例
        
        Args:
            data: 包含文档数据的字典
            preserve_id: 是否保留ID字段（用于覆盖更新）
            
        Returns:
            SearchDocument 实例
        """
        doc = cls()
        
        if preserve_id and 'id' in data:
            doc.id = data['id']
        
        doc.title = data.get('title', '')
        doc.content = data.get('content', '')
        doc.doc_type = data.get('doc_type')
        doc.tags = ','.join(data['tags']) if data.get('tags') else None
        
        if 'created_at' in data and data['created_at']:
            doc.created_at = datetime.fromisoformat(data['created_at'].replace('Z', '+00:00'))
        if 'updated_at' in data and data['updated_at']:
            doc.updated_at = datetime.fromisoformat(data['updated_at'].replace('Z', '+00:00'))
        
        return doc
    
    @staticmethod
    def validate_dict(data: Dict[str, Any], index: int = 0) -> List[Dict[str, Any]]:
        """
        验证导入的文档数据
        
        Args:
            data: 文档数据字典
            index: 文档在列表中的索引，用于错误报告
            
        Returns:
            错误列表，如果为空则表示验证通过
        """
        errors = []
        
        if not isinstance(data, dict):
            errors.append({
                'index': index,
                'error': 'Document must be an object'
            })
            return errors
        
        if 'title' not in data or not data.get('title'):
            errors.append({
                'index': index,
                'error': 'Title is required and cannot be empty'
            })
        
        if 'content' not in data or not data.get('content'):
            errors.append({
                'index': index,
                'error': 'Content is required and cannot be empty'
            })
        
        if 'tags' in data and data['tags'] is not None:
            if not isinstance(data['tags'], list):
                errors.append({
                    'index': index,
                    'error': 'Tags must be an array of strings'
                })
        
        if 'doc_type' in data and data['doc_type'] is not None:
            if not isinstance(data['doc_type'], str):
                errors.append({
                    'index': index,
                    'error': 'doc_type must be a string'
                })
        
        if 'created_at' in data and data['created_at'] is not None:
            if not isinstance(data['created_at'], str):
                errors.append({
                    'index': index,
                    'error': 'created_at must be a string in ISO format'
                })
        
        if 'updated_at' in data and data['updated_at'] is not None:
            if not isinstance(data['updated_at'], str):
                errors.append({
                    'index': index,
                    'error': 'updated_at must be a string in ISO format'
                })
        
        return errors
    
    def update_from_dict(self, data: Dict[str, Any]) -> None:
        """
        从字典更新现有文档
        
        Args:
            data: 包含更新数据的字典
        """
        if 'title' in data:
            self.title = data['title']
        if 'content' in data:
            self.content = data['content']
        if 'doc_type' in data:
            self.doc_type = data['doc_type']
        if 'tags' in data:
            self.tags = ','.join(data['tags']) if data['tags'] else None
        
        if 'created_at' in data and data['created_at']:
            self.created_at = datetime.fromisoformat(data['created_at'].replace('Z', '+00:00'))
        if 'updated_at' in data and data['updated_at']:
            self.updated_at = datetime.fromisoformat(data['updated_at'].replace('Z', '+00:00'))
    
    def __repr__(self):
        return f'<SearchDocument {self.id}: {self.title}>'
