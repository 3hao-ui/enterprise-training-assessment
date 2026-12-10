"""异常定义"""


class QuizGenerationError(Exception):
    """题库生成失败"""

    def __init__(self, message: str = "题库生成失败，请稍后重试"):
        self.message = message
        super().__init__(self.message)


class ReportGenerationError(Exception):
    """报告生成失败"""

    def __init__(self, message: str = "报告生成失败，请稍后重试"):
        self.message = message
        super().__init__(self.message)


class ContentFilterError(Exception):
    """内容过滤异常"""

    def __init__(self, message: str = "输入内容包含敏感词，请修改后重试"):
        self.message = message
        super().__init__(self.message)


class AuthenticationError(Exception):
    """鉴权失败"""

    def __init__(self, message: str = "未登录或登录已过期"):
        self.message = message
        super().__init__(self.message)


class PermissionDeniedError(Exception):
    """已登录但角色权限不足"""

    def __init__(self, message: str = "无权限执行该操作"):
        self.message = message
        super().__init__(self.message)


class BusinessError(Exception):
    """业务规则校验失败（参数冲突、资源不存在等）"""

    def __init__(self, message: str = "操作失败"):
        self.message = message
        super().__init__(self.message)


class KnowledgeBaseError(Exception):
    """知识库操作异常（格式/大小/数量校验失败、文档不存在或未就绪等）"""

    def __init__(self, message: str = "知识库操作失败"):
        self.message = message
        super().__init__(self.message)


class RateLimitError(Exception):
    """请求过于频繁"""

    def __init__(self, message: str = "请求过于频繁，请稍后再试"):
        self.message = message
        super().__init__(self.message)

